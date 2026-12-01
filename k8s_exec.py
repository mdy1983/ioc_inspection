# -*- coding: utf-8 -*-
"""K8s 集群内命令执行：在中间件 Pod 内运行客户端命令。

背景：绝大多数中间件（Redis/Nacos/Kafka/EMQX/XXL-JOB/Nginx/Traefik/Flink）以
StatefulSet/Deployment 部署在 K8s 集群内，巡检机在集群外，节点 IP:端口直连会被
Connection refused 拒绝。本模块通过 K8s API 的 exec 接口进入 Pod 执行命令，
使这些中间件的巡检项可以完全自动化。

同时提供 SSH 通道作为回退（进程方式部署的中间件）。
"""
import json
import os
import threading
import time

_LOCK = threading.Lock()
_CLIENT_CACHE = {}      # namespace -> (core_api, namespace)
_POD_CACHE = {}         # (namespace, hint) -> [(pod, [containers])]
_TS = threading.local()


# ---------- 配置读取 ----------
def _config_path():
    cands = [os.environ.get("IOC_CONFIG"),
             os.path.join(os.getcwd(), "config.json"),
             os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"),
             "/app/config.json"]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def load_config():
    p = _config_path()
    if not p:
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _kubeconfigs():
    k8s = load_config().get("k8s") or {}
    kcs = k8s.get("kubeconfigs")
    return kcs if isinstance(kcs, list) else []


def _skip_verify(content):
    """TLS 主机名校验失败时的降级：跳过证书校验并移除 CA 数据。"""
    try:
        import yaml
        doc = yaml.safe_load(content)
        if not isinstance(doc, dict):
            return content
        for c in doc.get("clusters") or []:
            if not isinstance(c, dict):
                continue
            cl = c.get("cluster")
            if not isinstance(cl, dict):
                continue
            cl.pop("certificate-authority-data", None)
            cl.pop("certificate-authority", None)
            cl["insecure-skip-tls-verify"] = True
        return yaml.safe_dump(doc, default_flow_style=False, sort_keys=False, allow_unicode=True)
    except Exception:
        return content


# ---------- 集群连接 ----------
def get_core(namespace=None):
    """返回 (CoreV1Api, namespace)；不可用时抛异常。

    加载 kubeconfig 会改写全局客户端配置，必须串行，避免并发互相覆盖。
    """
    ns = (namespace or os.environ.get("IOC_K8S_NS") or "space").strip() or "space"
    with _LOCK:
        hit = _CLIENT_CACHE.get(ns)
        if hit:
            return hit
        try:
            from kubernetes import client as k8s_client
            from kubernetes.config import load_kube_config
        except Exception as e:
            raise RuntimeError("kubernetes 客户端不可用: %s" % e)
        last = ""
        for kc in _kubeconfigs():
            content = (kc.get("content") or "").strip()
            if not content:
                continue
            for candidate in (content, _skip_verify(content)):
                path = None
                try:
                    import tempfile
                    fd, path = tempfile.mkstemp(suffix=".kubeconfig")
                    os.write(fd, candidate.encode("utf-8"))
                    os.close(fd)
                    load_kube_config(config_file=path)
                    core = k8s_client.CoreV1Api()
                    _CLIENT_CACHE[ns] = (core, ns)
                    return core, ns
                except Exception as e:
                    last = str(e)
                finally:
                    if path and os.path.exists(path):
                        try:
                            os.remove(path)
                        except Exception:
                            pass
        raise RuntimeError("无可用 K8s 集群连接: %s" % (last or "未配置 kubeconfig"))


# ---------- Pod 定位 ----------
# 中间件类型 -> Pod 名前缀（无法通过 Service 反查时的兜底）
POD_PREFIX_HINTS = {
    "redis": "middleware-redis", "nacos": "middleware-nacos", "kafka": "middleware-kafka",
    "emqx": "middleware-emqx", "xxl-job": "middleware-xxl-job", "rocketmq": "middleware-rocketmq",
    "nginx": "middleware-nginx", "traefik": "middleware-traefik", "flink": "flink-cluster",
    "rabbitmq": "middleware-rabbitmq", "elasticsearch": "middleware-elasticsearch",
    "cassandra": "middleware-cassandra", "mysql": "middleware-mysql", "postgresql": "middleware-postgres",
}


def _svc_name(hint):
    """把 svc 域名/IP 线索转成 Service 名。"""
    h = (hint or "").strip()
    if not h:
        return ""
    h = h.split(":")[0]
    if h.count(".") >= 1:
        h = h.split(".")[0]
    return h if h and not h.replace(".", "").isdigit() else ""


def find_pods(core, ns, hint="", prefix=""):
    """返回 [(pod_name, [container...])]，优先用 Service 反查，其次按名字前缀匹配。"""
    key = (ns, hint or "", prefix or "")
    with _LOCK:
        hit = _POD_CACHE.get(key)
    if hit is not None:
        return hit
    pods = []
    svc = _svc_name(hint)
    if svc:
        try:
            s = core.read_namespaced_service(svc, ns)
            sel = (s.spec.selector or {}) if s else {}
            if sel:
                ls = core.list_namespaced_pod(ns, label_selector=",".join(
                    "%s=%s" % (k, v) for k, v in sel.items()))
                for p in ls.items:
                    if p.status.phase == "Running":
                        pods.append((p.metadata.name, [c.name for c in (p.spec.containers or [])]))
        except Exception:
            pods = []
    if not pods and (prefix or svc):
        want = prefix or svc
        try:
            ls = core.list_namespaced_pod(ns)
            for p in ls.items:
                if p.status.phase != "Running":
                    continue
                name = p.metadata.name
                if name == want or name.startswith(want + "-"):
                    pods.append((name, [c.name for c in (p.spec.containers or [])]))
        except Exception:
            pods = []
    with _LOCK:
        _POD_CACHE[key] = pods
    return pods


# ---------- 命令执行 ----------
def _exec_once(core, ns, pod, container, argv, timeout):
    from kubernetes.stream import stream
    kw = {}
    if container:
        kw["container"] = container
    out = stream(core.connect_get_namespaced_pod_exec, pod, ns,
                 command=list(argv), stderr=True, stdin=False, stdout=True,
                 tty=False, _request_timeout=timeout, **kw)
    text = out if isinstance(out, str) else (out or b"").decode("utf-8", "replace")
    return True, text


def exec_in_pod(argv, namespace=None, pod="", container="", timeout=30, shell=True):
    """在 Pod 内执行命令，返回 (ok, output)。"""
    if isinstance(argv, str):
        argv = ["sh", "-c", argv] if shell else argv.split()
    core, ns = get_core(namespace)
    errors = []
    cands = [(pod, container)] if pod else []
    if not cands:
        cands = [(p, "") for p, _ in find_pods(core, ns)]
    if not cands:
        return False, "未找到可执行的 Pod（namespace=%s, hint=%s）" % (ns, pod or "")
    for pname, cname in cands:
        containers = [cname] if cname else []
        if not containers:
            try:
                meta = core.read_namespaced_pod(pname, ns)
                containers = [c.name for c in (meta.spec.containers or [])]
            except Exception as e:
                errors.append("读取容器列表失败 %s: %s" % (pname, str(e)[:80]))
                containers = [""]
        for cont in (containers or [""]):
            try:
                ok, text = _exec_once(core, ns, pname, cont, argv, timeout)
                if ok:
                    # 命令执行成功（输出可能为空，例如 grep 无匹配）
                    return True, text or ""
            except Exception as e:
                errors.append("%s/%s: %s" % (pname, cont or "-", str(e).replace("\n", " ")[:120]))
                # 该容器没有 shell 时，改用直接执行 argv 的方式再试一次
                if shell and isinstance(argv, (list, tuple)) and len(argv) >= 3 and argv[0] == "sh":
                    try:
                        ok, text = _exec_once(core, ns, pname, cont, list(argv[2:]), timeout)
                        if ok and (text or "").strip():
                            return True, text
                        errors.append("%s/%s 直接执行无输出" % (pname, cont or "-"))
                    except Exception as e2:
                        errors.append("%s/%s 直执行: %s" % (pname, cont or "-",
                                                           str(e2).replace("\n", " ")[:120]))
    return False, "; ".join(errors[:4]) or "执行失败"


# ---------- 组件级封装 ----------
class Executor:
    """按组件条目执行命令：优先 K8s Pod exec，回退 SSH 到节点。"""

    def __init__(self, entry, namespace=None):
        self.entry = entry or {}
        extra = self.entry.get("extra") or {}
        self.extra = extra
        self.namespace = namespace or extra.get("k8s_namespace") or "space"
        self.service = extra.get("service_host") or ""
        self.type = (self.entry.get("type") or "").strip().lower()
        self.prefix = extra.get("pod_prefix") or POD_PREFIX_HINTS.get(self.type, "")
        self._pod = None
        self._core = None

    # -- K8s --
    def _k8s_ready(self):
        if self._pod:
            return True
        if not (self.service or self.prefix):
            return False
        try:
            core, ns = get_core(self.namespace)
        except Exception:
            return False
        pods = find_pods(core, ns, self.service, self.prefix)
        if not pods:
            return False
        self._core, self._pod = core, pods[0][0]
        return True

    def run_k8s(self, argv, container="", timeout=30, shell=True):
        last = "无匹配的 Pod"
        for attempt in range(3):
            if self._k8s_ready():
                try:
                    ok, text = exec_in_pod(argv, self.namespace, self._pod, container, timeout, shell)
                    if ok and (text or "").strip():
                        return True, text
                    if ok:
                        # 输出为空：连接可能已失效，丢弃客户端缓存后重建再试
                        last = "命令无输出（连接可能失效）"
                        with _LOCK:
                            _CLIENT_CACHE.pop(self.namespace, None)
                    else:
                        last = (text or "").strip()[:200] or last
                        with _LOCK:
                            _CLIENT_CACHE.pop(self.namespace, None)
                except Exception as e:
                    last = str(e)[:200]
            else:
                last = "无匹配的 Pod（%s）" % (self.service or self.prefix or "-")
            try:
                time.sleep(0.8 * (attempt + 1))
            except Exception:
                pass
        return False, last

    # -- SSH --
    def run_ssh(self, cmd, timeout=30):
        try:
            import paramiko
        except Exception:
            return False, "未安装 paramiko"
        from component_checks import _ssh_credentials
        user, pwd, port = _ssh_credentials(self.entry)
        host = self.entry.get("host")
        try:
            cli = paramiko.SSHClient()
            cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            cli.connect(hostname=host, port=port, username=user, password=pwd,
                        timeout=8, look_for_keys=False, allow_agent=False)
            try:
                _, o, e = cli.exec_command(cmd, timeout=timeout)
                out = (o.read() or b"").decode("utf-8", "replace")
                err = (e.read() or b"").decode("utf-8", "replace")
            finally:
                cli.close()
            return True, (out + ("\n" + err if err.strip() else "")).strip()
        except Exception as ex:
            return False, str(ex)[:200]

    def run(self, argv, container="", timeout=30, shell=True, allow_ssh=True):
        """统一入口：先集群内 Pod exec，失败再回退 SSH。"""
        ok, out = self.run_k8s(argv, container=container, timeout=timeout, shell=shell)
        if ok:
            return True, out
        if allow_ssh:
            cmd = argv if isinstance(argv, str) else " ".join(argv)
            ok2, out2 = self.run_ssh(cmd, timeout=timeout)
            if ok2:
                return True, out2
            return False, out2 or out
        return False, out
