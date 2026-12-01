from flask import Flask, render_template, jsonify, request, Response
import psutil
import socket
import subprocess
import json
import os
import sys
import random
import base64
import re
import tempfile
import time
import ssl
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime as _dt, timezone, timedelta
import threading

import patrol_report_push as prp
import component_checks as cc
import security_checks as sc
import config_loader
import uuid

if getattr(sys, "frozen", False):
    os.chdir(config_loader.get_work_dir())

from config_loader import load_config, save_config_file
from ioc_logging import setup_logging_from_config_file

log = setup_logging_from_config_file()

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    HAS_APSCHEDULER = True
except ImportError:
    HAS_APSCHEDULER = False
    BackgroundScheduler = None
    CronTrigger = None

# 尝试导入数据库连接库
try:
    import pymysql
    HAS_PYMYSQL = True
except ImportError:
    HAS_PYMYSQL = False
    print("警告: pymysql未安装，MySQL连接可能不可用。请运行: pip install pymysql")

try:
    from kubernetes import client as k8s_client
    from kubernetes.config import load_kube_config
    HAS_K8S = True
except ImportError:
    HAS_K8S = False
    k8s_client = None
    load_kube_config = None
    print("警告: kubernetes 未安装，K8S 巡检可能不可用。请运行: pip install kubernetes")

try:
    import psycopg2
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False
    print("警告: psycopg2未安装，PostgreSQL连接可能不可用。请运行: pip install psycopg2-binary")

# 尝试导入paramiko，如果没有则使用subprocess方式
try:
    import paramiko
    HAS_PARAMIKO = True
except ImportError:
    HAS_PARAMIKO = False
    print("警告: paramiko未安装，密码认证可能不可用。请运行: pip install paramiko")

app = Flask(__name__)
_patrol_push_lock = threading.Lock()

# ---------- 巡检结果留存（第二次打开网页恢复上一次结果）----------
_LAST_INSPECTION_FILE = os.path.join("logs", "last_inspection.json")
_LAST_INSPECTION = {"updated_at": None}
_last_inspection_lock = threading.Lock()


def _last_inspection_path():
    """留存文件路径：优先 logs/（容器内已挂载持久化卷）；不可写时降级到临时目录。"""
    d = os.path.dirname(_LAST_INSPECTION_FILE)
    try:
        os.makedirs(d, exist_ok=True)
        probe = os.path.join(d, ".write_probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("1")
        os.remove(probe)
        return _LAST_INSPECTION_FILE
    except Exception:
        import tempfile
        return os.path.join(tempfile.gettempdir(), "ioc_last_inspection.json")


def _load_last_inspection():
    import tempfile
    for path in (os.path.join("logs", "last_inspection.json"),
                 os.path.join(tempfile.gettempdir(), "ioc_last_inspection.json")):
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict):
                    _LAST_INSPECTION.update(d)
                return
        except Exception:
            continue


def _cache_last(key, data):
    with _last_inspection_lock:
        try:
            _LAST_INSPECTION[key] = data
            _LAST_INSPECTION["updated_at"] = _dt.now().strftime("%Y-%m-%d %H:%M:%S")
            path = _last_inspection_path()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(_LAST_INSPECTION, f, ensure_ascii=False)
        except Exception:
            pass


def _cache_last_from_report(report):
    if not isinstance(report, dict):
        return
    for key in ("summary", "hosts", "middleware", "k8s", "databases", "components", "k8s_cluster"):
        if key in report:
            _cache_last(key, report[key])


_load_last_inspection()

# 导出报告多语言标签（HTML/Excel 共用）
EXPORT_LABELS = {
    "zh": {
        "report_title": "巡检报告",
        "generated_at": "生成时间",
        "overview": "概览",
        "type": "类型",
        "total": "总数",
        "normal": "正常",
        "abnormal": "异常",
        "host": "主机",
        "host_col": "主机",
        "middleware": "中间件",
        "k8s": "K8S",
        "database": "数据库",
        "ip": "IP",
        "name": "名称",
        "port": "端口",
        "status": "状态",
        "abnormal_note": "异常说明",
        "cluster": "集群",
        "namespace": "命名空间",
        "pod": "Pod",
        "restarts": "重启次数",
        "abnormal_note_k8s": "异常说明（容器/事件）",
        "no_data": "暂无数据",
        "container": "容器",
        "restart": "重启",
        "component": "组件",
        "comp_type": "类型",
        "comp_item": "巡检项",
        "item_status": "结果",
        "comp_detail": "巡检说明",
        "nodes_ready": "节点就绪",
        "workloads_not_ready": "未就绪工作负载",
    },
    "en": {
        "report_title": "Inspection Report",
        "generated_at": "Generated at",
        "overview": "Overview",
        "type": "Type",
        "total": "Total",
        "normal": "Normal",
        "abnormal": "Abnormal",
        "host": "Hosts",
        "host_col": "Host",
        "middleware": "Middleware",
        "k8s": "K8S",
        "database": "Databases",
        "ip": "IP",
        "name": "Name",
        "port": "Port",
        "status": "Status",
        "abnormal_note": "Abnormal Note",
        "cluster": "Cluster",
        "namespace": "Namespace",
        "pod": "Pod",
        "restarts": "Restarts",
        "abnormal_note_k8s": "Abnormal (containers/events)",
        "no_data": "No data",
        "container": "Container",
        "restart": "Restart",
        "component": "Components",
        "comp_type": "Type",
        "comp_item": "Check Item",
        "item_status": "Result",
        "comp_detail": "Detail",
        "nodes_ready": "Nodes Ready",
        "workloads_not_ready": "Workloads Not Ready",
    },
}

# ---------- 加载配置（深度合并见 config_loader.py）----------
def load_thresholds():
    """加载阈值配置"""
    config = load_config()
    return config.get("thresholds", {})

# ---------- 主机监控 ----------
def get_remote_host_info(ip, ssh_config):
    """通过SSH获取远程主机信息"""
    username = ssh_config.get("username", "root")
    port = ssh_config.get("port", 22)
    timeout = ssh_config.get("timeout", 5)
    password = ssh_config.get("password", "")
    key_file = ssh_config.get("key_file", "")
    
    # 优先使用paramiko（支持密码认证）
    if HAS_PARAMIKO:
        return get_remote_host_info_paramiko(ip, username, port, timeout, password, key_file)
    else:
        # 回退到subprocess方式（仅支持密钥认证）
        return get_remote_host_info_subprocess(ip, username, port, timeout, password, key_file)

def get_remote_host_info_paramiko(ip, username, port, timeout, password, key_file):
    """使用paramiko库进行SSH连接（支持密码和密钥认证）"""
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        # 尝试连接
        try:
            if key_file and os.path.exists(key_file):
                # 使用密钥认证
                ssh.connect(
                    hostname=ip,
                    port=port,
                    username=username,
                    key_filename=key_file,
                    timeout=timeout,
                    look_for_keys=False,
                    allow_agent=False
                )
            elif password:
                # 使用密码认证
                ssh.connect(
                    hostname=ip,
                    port=port,
                    username=username,
                    password=password,
                    timeout=timeout,
                    look_for_keys=False,
                    allow_agent=False
                )
            else:
                # 尝试使用默认密钥
                ssh.connect(
                    hostname=ip,
                    port=port,
                    username=username,
                    timeout=timeout
                )
        except paramiko.AuthenticationException:
            return {"success": False, "error": "SSH认证失败，请检查用户名、密码或密钥"}
        except paramiko.SSHException as e:
            return {"success": False, "error": f"SSH连接错误: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"连接失败: {str(e)}"}
        
        # 执行命令获取系统信息
        remote_cmd = "cpu=$(top -bn1 | grep 'Cpu(s)' | sed 's/.*, *\\([0-9.]*\\)%* id.*/\\1/' | awk '{print 100 - $1}'); mem=$(free | grep Mem | awk '{printf \"%.2f\", $3/$2 * 100.0}'); disk=$(df / | awk 'NR==2 {print $5}' | sed 's/%//'); echo \"$cpu|$mem|$disk\""
        
        stdin, stdout, stderr = ssh.exec_command(remote_cmd, timeout=timeout)
        exit_status = stdout.channel.recv_exit_status()
        
        if exit_status == 0:
            output = stdout.read().decode('utf-8').strip()
            stderr_output = stderr.read().decode('utf-8').strip()
            
            # 过滤掉可能的警告信息
            lines = [line for line in output.split('\n') if '|' in line]
            if lines:
                parts = lines[-1].split("|")
                if len(parts) == 3:
                    try:
                        cpu = float(parts[0].strip()) if parts[0].strip() else 0
                        memory = float(parts[1].strip()) if parts[1].strip() else 0
                        disk = float(parts[2].strip()) if parts[2].strip() else 0
                        disks = []
                        try:
                            stdin2, stdout2, stderr2 = ssh.exec_command("df -h", timeout=timeout)
                            df_out = stdout2.read().decode("utf-8", errors="ignore")
                            cfg = load_config()
                            dth = int((cfg.get("thresholds") or {}).get("disk", 85) or 85)
                            disks = _disks_for_watch_list(df_out, _get_disk_watch_mounts(), dth)
                        except Exception:
                            pass
                        ssh.close()
                        return {
                            "cpu": round(cpu, 2),
                            "memory": round(memory, 2),
                            "disk": round(disk, 2),
                            "disks": disks,
                            "success": True
                        }
                    except ValueError as e:
                        pass
            
            error_msg = stderr_output if stderr_output else "命令执行失败，无法解析输出"
            ssh.close()
            return {"success": False, "error": error_msg}
        else:
            error_msg = stderr.read().decode('utf-8').strip()
            ssh.close()
            return {"success": False, "error": f"命令执行失败 (退出码: {exit_status}): {error_msg}"}
            
    except Exception as e:
        return {"success": False, "error": f"SSH连接异常: {str(e)}"}

def get_remote_host_info_subprocess(ip, username, port, timeout, password, key_file):
    """使用subprocess进行SSH连接（仅支持密钥认证）"""
    try:
        # 如果没有paramiko，只能使用密钥认证
        if not key_file or not os.path.exists(key_file):
            if password:
                return {"success": False, "error": "密码认证需要安装paramiko库，请运行: pip install paramiko"}
            else:
                return {"success": False, "error": "未配置SSH密钥或密码"}
        
        # 构建SSH命令基础参数
        ssh_base = ["ssh", "-o", "StrictHostKeyChecking=no", 
                   "-o", "ConnectTimeout={}".format(timeout),
                   "-o", "BatchMode=yes",
                   "-o", "LogLevel=ERROR",
                   "-i", key_file]
        
        if port != 22:
            ssh_base.extend(["-p", str(port)])
        
        ssh_target = "{}@{}".format(username, ip)
        
        # 执行命令：先取 cpu/mem/disk，再输出 df -h（仅保留 2 级及以内挂载点由后端过滤）
        remote_cmd = "cpu=$(top -bn1 | grep 'Cpu(s)' | sed 's/.*, *\\([0-9.]*\\)%* id.*/\\1/' | awk '{print 100 - $1}'); mem=$(free | grep Mem | awk '{printf \"%.2f\", $3/$2 * 100.0}'); disk=$(df / | awk 'NR==2 {print $5}' | sed 's/%//'); echo \"$cpu|$mem|$disk\"; echo '---DF---'; df -h"
        
        ssh_cmd = ssh_base + [ssh_target, remote_cmd]
        
        result = subprocess.run(
            ssh_cmd, 
            capture_output=True,
            text=True,
            timeout=timeout + 2
        )
        
        if result.returncode == 0 and result.stdout.strip():
            output = result.stdout.strip()
            lines = output.split("\n")
            data_lines = [line for line in lines if "|" in line]
            if data_lines:
                parts = data_lines[-1].split("|")
                if len(parts) == 3:
                    try:
                        cpu = float(parts[0].strip()) if parts[0].strip() else 0
                        memory = float(parts[1].strip()) if parts[1].strip() else 0
                        disk = float(parts[2].strip()) if parts[2].strip() else 0
                        disks = []
                        idx = next((i for i, L in enumerate(lines) if L.strip() == "---DF---"), -1)
                        if idx >= 0:
                            df_text = "\n".join(lines[idx + 1:])
                            cfg = load_config()
                            dth = int((cfg.get("thresholds") or {}).get("disk", 85) or 85)
                            disks = _disks_for_watch_list(df_text, _get_disk_watch_mounts(), dth)
                        return {
                            "cpu": round(cpu, 2),
                            "memory": round(memory, 2),
                            "disk": round(disk, 2),
                            "disks": disks,
                            "success": True
                        }
                    except ValueError:
                        pass
        
        error_msg = result.stderr.strip() if result.stderr else "SSH连接失败或命令执行失败"
        return {"success": False, "error": error_msg}
        
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "连接超时"}
    except FileNotFoundError:
        return {"success": False, "error": "SSH命令未找到，请确保已安装OpenSSH客户端"}
    except Exception as e:
        return {"success": False, "error": str(e)}

def get_local_host_info():
    """获取本地主机信息（作为备用方案）"""
    try:
        cpu = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory().percent
        try:
            disk = psutil.disk_usage('/').percent
        except Exception:
            disk = psutil.disk_usage('C:\\').percent
        th = load_config().get("thresholds") or {}
        disk_th = int(th.get("disk", 85) or 85)
        disks = _local_disks_for_watch(_get_disk_watch_mounts(), disk_th)
        return {
            "cpu": round(cpu, 2),
            "memory": round(memory, 2),
            "disk": round(disk, 2),
            "disks": disks,
            "success": True
        }
    except Exception:
        return {"success": False, "error": "获取本地信息失败"}

def _normalize_mount_key(mount):
    """用于匹配 df 挂载点列：根为 '/'，其余去掉尾部 '/'。"""
    if not mount or not isinstance(mount, str):
        return "/"
    m = mount.strip()
    if not m or m == "/":
        return "/"
    return m.rstrip("/")


def _parse_df_h_to_map(text):
    """解析 df -h 全部行，挂载点 -> {mount, size, used, avail, use_pct}（同一路径后者覆盖前者）。"""
    m = {}
    if not text:
        return m
    for line in text.strip().split("\n")[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 6:
            continue
        try:
            size, used, avail = parts[1], parts[2], parts[3]
            use_pct_str = parts[4].replace("%", "")
            use_pct = float(use_pct_str) if use_pct_str else 0
            mount = " ".join(parts[5:]).strip()
            key = _normalize_mount_key(mount)
            m[key] = {
                "mount": mount,
                "size": size,
                "used": used,
                "avail": avail,
                "use_pct": round(use_pct, 2),
            }
        except (ValueError, IndexError):
            continue
    return m


def _disks_for_watch_list(df_text, watch_mounts, disk_threshold):
    """按配置的挂载点列表巡检：超 disk_threshold 为 high；df 中无该挂载点为 missing（仅说明，不判主机异常）。"""
    dm = _parse_df_h_to_map(df_text)
    out = []
    for raw in watch_mounts or []:
        path = (raw or "").strip() or "/"
        key = _normalize_mount_key(path)
        if key not in dm:
            out.append({
                "mount": path,
                "size": "-",
                "used": "-",
                "avail": "-",
                "use_pct": None,
                "watch_state": "missing",
            })
        else:
            info = dm[key]
            pct = info.get("use_pct") or 0
            st = "high" if pct > disk_threshold else "ok"
            out.append({
                "mount": info.get("mount", path),
                "size": info.get("size", "-"),
                "used": info.get("used", "-"),
                "avail": info.get("avail", "-"),
                "use_pct": pct,
                "watch_state": st,
            })
    return out


def _get_disk_watch_mounts():
    th = load_config().get("thresholds") or {}
    w = th.get("disk_watch_mounts")
    if isinstance(w, list) and len(w) > 0:
        return [str(x).strip() for x in w if str(x).strip()]
    return ["/", "/data", "/var", "/usr", "/home"]


def _local_disks_for_watch(watch_mounts, disk_threshold):
    """本机 psutil：按挂载点列表巡检（与远程 df 逻辑一致）。"""
    dm = {}
    try:
        for p in psutil.disk_partitions(all=False):
            mp = p.mountpoint
            key = _normalize_mount_key(mp)
            try:
                usage = psutil.disk_usage(mp)
                total_gb = usage.total / (1024 ** 3)
                used_gb = usage.used / (1024 ** 3)
                avail_gb = usage.free / (1024 ** 3)

                def _fmt(x):
                    if x >= 1024:
                        return f"{x / 1024:.1f}T"
                    return f"{x:.1f}G"

                dm[key] = {
                    "mount": mp,
                    "size": _fmt(total_gb),
                    "used": _fmt(used_gb),
                    "avail": _fmt(avail_gb),
                    "use_pct": round(usage.percent, 2),
                }
            except (OSError, PermissionError):
                continue
    except Exception:
        pass
    out = []
    for raw in watch_mounts or []:
        path = (raw or "").strip() or "/"
        key = _normalize_mount_key(path)
        if key not in dm:
            out.append({
                "mount": path,
                "size": "-",
                "used": "-",
                "avail": "-",
                "use_pct": None,
                "watch_state": "missing",
            })
        else:
            info = dm[key]
            pct = info.get("use_pct") or 0
            st = "high" if pct > disk_threshold else "ok"
            out.append({**info, "watch_state": st})
    return out


def check_host_status(cpu, memory, disk, thresholds, disk_watch_results=None):
    """根据阈值判断主机状态；仅配置的挂载点使用率超阈值判异常；无该路径挂载不判异常。"""
    if cpu > thresholds.get("cpu", 80) or memory > thresholds.get("memory", 80) or disk > thresholds.get("disk", 85):
        return "异常"
    if disk_watch_results:
        for d in disk_watch_results:
            if d.get("watch_state") == "high":
                return "异常"
    return "正常"


def _host_build_threshold_alerts(cpu, memory, disk, disks, thresholds):
    """根据采集到的指标生成阈值类告警（供详情与导出共用）。"""
    alerts = []
    th = thresholds or {}
    if (cpu or 0) > th.get("cpu", 80):
        alerts.append({
            "type": "cpu",
            "level": "warning",
            "message": f"CPU使用率 {cpu}% 超过阈值 {th.get('cpu', 80)}%",
        })
    if (memory or 0) > th.get("memory", 80):
        alerts.append({
            "type": "memory",
            "level": "warning",
            "message": f"内存使用率 {memory}% 超过阈值 {th.get('memory', 80)}%",
        })
    if (disk or 0) > th.get("disk", 85):
        alerts.append({
            "type": "disk",
            "level": "warning",
            "message": f"根分区磁盘使用率 {disk}% 超过阈值 {th.get('disk', 85)}%",
        })
    disk_th = th.get("disk", 85)
    for d in disks or []:
        if d.get("watch_state") == "high":
            alerts.append({
                "type": "disk",
                "level": "warning",
                "message": f"挂载点 {d.get('mount', '')} 使用率 {d.get('use_pct')}% 超过阈值 {disk_th}%",
            })
    return alerts


def _host_format_ssh_exception(exc):
    """将 SSH 异常转为可读中文说明。"""
    if HAS_PARAMIKO and isinstance(exc, paramiko.AuthenticationException):
        return "SSH认证失败，请检查用户名、密码或密钥"
    msg = str(exc or "").strip()
    low = msg.lower()
    if "authentication failed" in low or "认证" in msg:
        return "SSH认证失败，请检查用户名、密码或密钥"
    if "timed out" in low or "timeout" in low:
        return f"连接超时: {msg}" if msg else "连接超时"
    if "refused" in low or "no route" in low or "unreachable" in low:
        return f"无法连接主机（端口不通或网络不可达）: {msg}" if msg else "无法连接主机（端口不通或网络不可达）"
    return f"获取详细信息失败: {msg}" if msg else "无法连接主机"


def collect_single_host(ip, thresholds, ssh_config, use_local_fallback=False):
    """收集单个主机信息"""
    if not ip or ip.strip() == "":
        return None
    
    ip = ip.strip()
    
    # 尝试远程获取
    info = get_remote_host_info(ip, ssh_config)
    
    # 如果远程获取失败，根据配置决定是否使用本地数据
    if not info.get("success", False):
        if use_local_fallback:
            print(f"警告: 无法连接主机 {ip}，使用本地数据作为备用")
            info = get_local_host_info()
        else:
            err = info.get("error") or "无法连接主机"
            print(f"错误: 无法连接主机 {ip}: {err}")
            return {
                "ip": ip,
                "cpu": 0,
                "memory": 0,
                "disk": 0,
                "disks": [],
                "status": "异常",
                "error": err,
            }
    
    if info.get("success", False):
        cpu = info.get("cpu", 0)
        memory = info.get("memory", 0)
        disk = info.get("disk", 0)
        status = check_host_status(cpu, memory, disk, thresholds, info.get("disks"))
        
        return {
            "ip": ip,
            "cpu": cpu,
            "memory": memory,
            "disk": disk,
            "disks": info.get("disks", []),
            "status": status
        }
    else:
        err = info.get("error") or "无法连接主机"
        return {
            "ip": ip,
            "cpu": 0,
            "memory": 0,
            "disk": 0,
            "disks": [],
            "status": "异常",
            "error": err,
        }

def _host_backup_summary(backup_info):
    """把某主机的备份任务探测结果汇总为便于展示的字段。"""
    if not backup_info:
        return {"status": "未探测", "detail": "未执行备份任务探测（可在自动探测中执行）", "tasks": []}
    tasks = backup_info.get("tasks") or []
    if not tasks:
        return {"status": "无任务", "detail": "该主机未发现数据库备份计划任务", "tasks": []}
    status = "未知"
    for tk in tasks:
        if tk.get("status") == "成功":
            status = "成功"
            break
        if tk.get("status") in ("失败", "未备份"):
            status = tk.get("status")
    ok_task = next((tk for tk in tasks if tk.get("status") == "成功"), tasks[0])
    return {
        "status": status,
        "detail": ok_task.get("detail") or "",
        "cron": ok_task.get("cron") or "",
        "script": ok_task.get("script") or "",
        "files": ok_task.get("files") or [],
        "tasks": tasks,
    }


def collect_hosts():
    """收集主机信息，支持并发远程监控"""
    config = load_config()
    thresholds = config.get("thresholds", {})
    ssh_config = config.get("ssh", {})
    
    # 读取主机列表，格式: ip 或 ip:user:password:name(4段,端口22) 或 ip:port:user:password:name(5段)
    host_entries = []
    if os.path.exists("hosts.txt"):
        with open("hosts.txt", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(":")
                ip = parts[0].strip()
                if not ip:
                    continue
                if len(parts) >= 5:
                    port = int(parts[1].strip()) if parts[1].strip().isdigit() else 22
                    username = parts[2].strip() or ssh_config.get("username", "root")
                    password = parts[3].strip() or ssh_config.get("password", "")
                    name = parts[4].strip()
                else:
                    port = 22
                    username = parts[1].strip() if len(parts) >= 2 else ssh_config.get("username", "root")
                    password = parts[2].strip() if len(parts) >= 3 else ssh_config.get("password", "")
                    name = parts[3].strip() if len(parts) >= 4 else ""
                host_entries.append({"ip": ip, "port": port, "username": username, "password": password, "name": name})
    
    if not host_entries:
        return []
    
    # 并发收集主机信息（最多10个并发）
    data = []
    max_workers = min(10, len(host_entries))
    name_map = {h["ip"]: h.get("name", "") for h in host_entries}
    backup_map = _load_backup_status()
    
    def _collect_one(entry):
        ip = entry["ip"]
        port = entry.get("port", 22) or 22
        username = entry.get("username", "") or ssh_config.get("username", "root")
        password = entry.get("password", "") or ssh_config.get("password", "")
        cfg = {**ssh_config, "username": username, "password": password, "port": int(port) if port else 22}
        return collect_single_host(ip, thresholds, cfg, use_local_fallback=False)
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(_collect_one, entry): entry["ip"]
            for entry in host_entries
        }
        
        for future in as_completed(futures):
            ip = futures[future]
            try:
                result = future.result()
                if result:
                    result["name"] = name_map.get(ip, "")
                    result["backup"] = _host_backup_summary(backup_map.get(ip))
                    data.append(result)
            except Exception as e:
                print(f"Error processing host {ip}: {e}")
                data.append({
                    "ip": ip,
                    "name": name_map.get(ip, ""),
                    "cpu": 0,
                    "memory": 0,
                    "disk": 0,
                    "status": "异常",
                    "error": str(e),
                    "backup": _host_backup_summary(backup_map.get(ip)),
                })
    
    # 与上一次巡检比较 CPU/内存/磁盘：增长超过阈值（百分点）判定为异常
    _apply_resource_growth(data, thresholds)
    return data


def _resource_growth_thresholds(thresholds):
    """资源增长阈值（百分点）：统一基准 + CPU/内存/磁盘单独覆盖。0 表示关闭该项判定。"""
    th = thresholds or {}
    try:
        base = float(th.get("resource_growth_percent", 1))
    except (TypeError, ValueError):
        base = 1.0
    if base < 0:
        base = 0.0
    out = {"cpu": base, "memory": base, "disk": base}
    for key in ("cpu", "memory", "disk"):
        raw = th.get("%s_growth_percent" % key)
        if raw is None or raw == "":
            continue
        try:
            out[key] = max(0.0, float(raw))
        except (TypeError, ValueError):
            pass
    return out


def _apply_resource_growth(data, thresholds):
    """把「较上次巡检增长超过阈值」的主机标记为异常。"""
    limits = _resource_growth_thresholds(thresholds)
    try:
        prev_list = _LAST_INSPECTION.get("hosts") or []
    except Exception:
        prev_list = []
    prev = {}
    for p in prev_list:
        if isinstance(p, dict) and p.get("ip"):
            prev[str(p["ip"])] = p
    for h in data:
        old_host = prev.get(str(h.get("ip")))
        if not old_host:
            continue
        marks = []
        for key, label in (("cpu", "CPU"), ("memory", "内存"), ("disk", "磁盘")):
            limit = limits.get(key, 1.0)
            if limit <= 0:
                continue
            try:
                cur = float(h.get(key) or 0)
                old = float(old_host.get(key) or 0)
            except (TypeError, ValueError):
                continue
            if old <= 0:
                continue
            delta = cur - old
            if delta > limit:
                marks.append("%s 较上次上升 %.1f 个百分点（上次 %.1f%% → 本次 %.1f%%，阈值 %g）"
                             % (label, delta, old, cur, limit))
        if marks:
            h["status"] = "异常"
            h["growth_alerts"] = marks
            tip = "；".join(marks)
            h["error"] = (h.get("error") + "；" if h.get("error") else "") + "资源增长异常：" + tip
    return data

# ---------- 中间件 ----------
def _read_lines_any_encoding(path: str):
    """
    Read text file lines with a tolerant encoding strategy.
    On Windows, default encoding may be GBK which can fail if the file is UTF-8.
    """
    for enc in ("utf-8", "utf-8-sig", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.readlines()
        except UnicodeDecodeError:
            continue
        except FileNotFoundError:
            return []
    # Last resort: ignore undecodable bytes
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.readlines()
    except FileNotFoundError:
        return []

def check_port(ip, port):
    try:
        s = socket.socket()
        s.settimeout(2)
        s.connect((ip, int(port)))
        s.close()
        return "正常"
    except:
        return "异常"

def collect_middleware():
    data = []
    for line in _read_lines_any_encoding("middleware.txt"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(":")
            # 兼容老格式 ip:port，也支持新格式 ip:port:name
            if len(parts) >= 2:
                ip, port = parts[0], parts[1]
                name = parts[2] if len(parts) >= 3 else ""
                via = parts[3].strip() if len(parts) >= 4 else ""
                # 无名条目（未识别出服务名）不参与巡检、不展示
                if _is_generic_mw_name(name):
                    continue
                # 数据监控类组件（node-exporter / prometheus 等）不是业务中间件，不巡检
                if cc._is_monitoring_name(name):
                    continue
                # MySQL / Cassandra 等已归入「数据库」，不在中间件页签展示
                if _db_like_type(name, port):
                    continue
                # 进程 / K8s 工作负载识别到的服务：服务在运行，端口未必对外暴露
                if via in ("process", "k8s"):
                    data.append({
                        "ip": ip,
                        "port": port,
                        "name": name,
                        "via": via,
                        "status": "正常"
                    })
                else:
                    data.append({
                        "ip": ip,
                        "port": port,
                        "name": name,
                        "via": via,
                        "status": check_port(ip, port)
                    })
    return data

# ---------- 数据库 ----------
def check_database_connection(host, port, username, password, db_type):
    """检查数据库连接和基本状态（整个数据库实例）"""
    try:
        timeout = 5
        if db_type == "mysql":
            if not HAS_PYMYSQL:
                return {"success": False, "error": "pymysql未安装"}
            conn = None
            cursor = None
            try:
                # MySQL连接时不指定database，连接到整个实例
                conn = pymysql.connect(
                    host=host,
                    port=int(port),
                    user=username,
                    password=password,
                    connect_timeout=timeout,
                    read_timeout=timeout,
                    write_timeout=timeout
                )
                cursor = conn.cursor()
                
                # 获取基本状态信息（整个实例的）
                cursor.execute("SHOW STATUS LIKE 'Threads_connected'")
                result = cursor.fetchone()
                threads_connected = int(result[1]) if result and len(result) > 1 and result[1] else 0
                
                cursor.execute("SHOW VARIABLES LIKE 'max_connections'")
                result = cursor.fetchone()
                max_connections = int(result[1]) if result and len(result) > 1 and result[1] else 0
                
                cursor.execute("SHOW STATUS LIKE 'Slow_queries'")
                result = cursor.fetchone()
                slow_queries = int(result[1]) if result and len(result) > 1 and result[1] else 0
                
                # 尝试获取Query Cache命中率（MySQL 5.7及之前）
                cache_hit_rate = 0
                cursor.execute("SHOW VARIABLES LIKE 'query_cache_type'")
                qc_type = cursor.fetchone()
                if qc_type and len(qc_type) > 1 and qc_type[1] != 'OFF':
                    cursor.execute("SHOW STATUS LIKE 'Qcache_hits'")
                    result = cursor.fetchone()
                    qcache_hits = int(result[1]) if result and len(result) > 1 and result[1] else 0
                    cursor.execute("SHOW STATUS LIKE 'Com_select'")
                    result = cursor.fetchone()
                    com_select = int(result[1]) if result and len(result) > 1 and result[1] else 0
                    if (qcache_hits + com_select) > 0:
                        cache_hit_rate = (qcache_hits / (qcache_hits + com_select) * 100)
                
                # 如果Query Cache未启用，使用InnoDB Buffer Pool命中率（更通用）
                if cache_hit_rate == 0:
                    try:
                        cursor.execute("SHOW STATUS LIKE 'Innodb_buffer_pool_read_requests'")
                        result = cursor.fetchone()
                        read_requests = int(result[1]) if result and len(result) > 1 and result[1] else 0
                        cursor.execute("SHOW STATUS LIKE 'Innodb_buffer_pool_reads'")
                        result = cursor.fetchone()
                        disk_reads = int(result[1]) if result and len(result) > 1 and result[1] else 0
                        if read_requests > 0:
                            cache_hit_rate = ((read_requests - disk_reads) / read_requests * 100)
                    except:
                        pass
                
                # 获取数据库列表（无 SHOW DATABASES 权限时跳过，不视为连接失败）
                databases = []
                try:
                    cursor.execute("SHOW DATABASES")
                    databases = [row[0] for row in cursor.fetchall() if row[0] not in ['information_schema', 'performance_schema', 'mysql', 'sys']]
                except Exception:
                    databases = []
                
                conn_usage = (threads_connected / max_connections * 100) if max_connections else 0
                
                # 尝试获取数据库文件大小（转换为GB）
                # 注意：这个查询可能较慢，需要更长的超时时间，但不应该影响基本连接检查
                db_disk_size_gb = 0
                try:
                    # 为这个慢查询创建新的连接，使用更长的超时时间
                    size_conn = pymysql.connect(
                        host=host,
                        port=int(port),
                        user=username,
                        password=password,
                        connect_timeout=timeout,
                        read_timeout=120,  # 增加到60秒，因为这个查询可能很慢
                        write_timeout=timeout
                    )
                    size_cursor = size_conn.cursor()
                    try:
                        size_cursor.execute("""
                            SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024 / 1024, 2) AS 'DB Size in GB'
                            FROM information_schema.tables
                            WHERE table_schema NOT IN ('information_schema', 'performance_schema', 'mysql', 'sys')
                        """)
                        result = size_cursor.fetchone()
                        if result and result[0] is not None:
                            # 处理Decimal类型或其他数值类型
                            db_disk_size_gb = float(result[0])
                    finally:
                        size_cursor.close()
                        size_conn.close()
                except Exception as e:
                    # 如果查询失败，记录但不影响其他数据
                    print(f"Warning: Failed to get database size: {e}")
                    pass
                
                result = {
                    "success": True,
                    "connection_usage": round(conn_usage, 2),
                    "slow_queries": slow_queries,
                    "cache_hit_rate": round(cache_hit_rate, 2),
                    "max_connections": max_connections,
                    "current_connections": threads_connected,
                    "database_count": len(databases),
                    "databases": databases[:10],  # 只返回前10个数据库名
                    "db_disk_size_gb": round(db_disk_size_gb, 2)  # 数据库文件大小（GB）
                }
                
                # 确保连接正确关闭
                if cursor:
                    try:
                        cursor.close()
                    except:
                        pass
                if conn:
                    try:
                        conn.close()
                    except:
                        pass
                
                return result
            except Exception as e:
                # 已建立连接说明实例在线：权限/指标类错误只作提示，不判定为宕机
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass
                    return {"success": True, "error": str(e), "connection_usage": 0,
                            "slow_queries": 0, "cache_hit_rate": 0, "max_connections": 0,
                            "current_connections": 0, "database_count": 0, "databases": [],
                            "db_disk_size_gb": 0}
                # 确保连接正确关闭，即使出现异常
                if cursor:
                    try:
                        cursor.close()
                    except:
                        pass
                if conn:
                    try:
                        conn.close()
                    except:
                        pass
                
                # 确保错误信息格式正确
                error_msg = str(e)
                if isinstance(e, tuple):
                    error_msg = str(e[0]) if len(e) > 0 else str(e)
                elif hasattr(e, 'args') and len(e.args) > 0:
                    error_msg = str(e.args[0])
                return {"success": False, "error": error_msg}
                
        elif db_type == "redis":
            try:
                # 通过原生socket执行 AUTH/PING/INFO
                def _resp_bulk(s_val):
                    b = str(s_val).encode("utf-8")
                    return f"${len(b)}\r\n".encode("utf-8") + b + b"\r\n"

                def _resp_array(*parts):
                    out = f"*{len(parts)}\r\n".encode("utf-8")
                    for p in parts:
                        out += _resp_bulk(p)
                    return out

                s = socket.socket()
                s.settimeout(timeout)
                s.connect((host, int(port)))

                # 有密码则先 AUTH，再 PING（避免 requirepass 时直接 PING 得到 NOAUTH）
                if password:
                    if username:
                        s.sendall(_resp_array("AUTH", username, password))
                    else:
                        s.sendall(_resp_array("AUTH", password))
                    auth_resp = s.recv(1024)
                    if not auth_resp.startswith(b"+OK"):
                        s.close()
                        err = auth_resp.decode("utf-8", errors="ignore").strip()
                        return {"success": False, "error": f"Redis AUTH失败: {err}"}

                s.sendall(_resp_array("PING"))
                resp = s.recv(1024)
                if b"PONG" not in resp:
                    s.close()
                    err = resp.decode("utf-8", errors="ignore").strip()
                    return {"success": False, "error": f"Redis PING失败: {err or 'empty response'}"}

                # 获取INFO
                s.sendall(_resp_array("INFO"))
                info_chunks = []
                while True:
                    try:
                        chunk = s.recv(4096)
                        if not chunk:
                            break
                        info_chunks.append(chunk)
                        if chunk.endswith(b"\r\n") and b"# Keyspace" in b"".join(info_chunks):
                            # 尽量读取完主要内容
                            break
                    except socket.timeout:
                        break
                s.close()

                info_text = b"".join(info_chunks).decode("utf-8", errors="ignore")
                info = {}
                for line in info_text.splitlines():
                    if not line or line.startswith("#") or ":" not in line:
                        continue
                    k, v = line.split(":", 1)
                    info[k.strip()] = v.strip()

                hits = int(info.get("keyspace_hits", "0") or 0)
                misses = int(info.get("keyspace_misses", "0") or 0)
                cache_hit_rate = (hits / (hits + misses) * 100) if (hits + misses) > 0 else 0

                current_connections = int(info.get("connected_clients", "0") or 0)
                max_connections = int(info.get("maxclients", "0") or 0)
                conn_usage = (current_connections / max_connections * 100) if max_connections else 0

                used_memory = int(info.get("used_memory", "0") or 0)
                used_memory_mb = round(used_memory / 1024 / 1024, 2) if used_memory else 0
                uptime_seconds = int(info.get("uptime_in_seconds", "0") or 0)
                uptime_days = round(uptime_seconds / 86400, 2) if uptime_seconds else 0
                redis_version = info.get("redis_version", "")
                redis_role = info.get("role", "")

                # 统计有数据的DB数量
                db_count = 0
                for k in info.keys():
                    if k.startswith("db"):
                        db_count += 1

                return {
                    "success": True,
                    "connection_usage": round(conn_usage, 2),
                    "slow_queries": 0,
                    "cache_hit_rate": round(cache_hit_rate, 2),
                    "max_connections": max_connections,
                    "current_connections": current_connections,
                    "database_count": db_count,
                    "databases": [],
                    "db_disk_size_gb": 0,
                    "redis_used_memory_mb": used_memory_mb,
                    "redis_uptime_seconds": uptime_seconds,
                    "redis_uptime_days": uptime_days,
                    "redis_version": redis_version,
                    "redis_role": redis_role
                }
            except Exception as e:
                return {"success": False, "error": str(e)}
        elif db_type == "postgresql":
            if not HAS_PSYCOPG2:
                return {"success": False, "error": "psycopg2未安装"}
            conn = None
            cursor = None
            try:
                # PostgreSQL连接时使用默认的postgres数据库
                conn = psycopg2.connect(
                    host=host,
                    port=int(port),
                    database="postgres",  # 使用默认数据库
                    user=username,
                    password=password,
                    connect_timeout=timeout
                )
                cursor = conn.cursor()
                
                # 获取连接数（整个实例的）
                cursor.execute("SELECT count(*) FROM pg_stat_activity")
                current_connections = cursor.fetchone()[0]
                cursor.execute("SHOW max_connections")
                max_connections = int(cursor.fetchone()[0])
                
                # 获取数据库列表
                cursor.execute("SELECT datname FROM pg_database WHERE datistemplate = false")
                databases = [row[0] for row in cursor.fetchall()]
                
                conn_usage = (current_connections / max_connections * 100) if max_connections else 0
                
                # 尝试获取数据库文件大小（转换为GB）
                db_disk_size_gb = 0
                try:
                    cursor.execute("""
                        SELECT ROUND(SUM(pg_database_size(datname)) / 1024.0 / 1024.0 / 1024.0, 2) AS total_size_gb
                        FROM pg_database
                        WHERE datistemplate = false
                    """)
                    result = cursor.fetchone()
                    if result and result[0]:
                        db_disk_size_gb = float(result[0])
                except:
                    pass
                
                result = {
                    "success": True,
                    "connection_usage": round(conn_usage, 2),
                    "slow_queries": 0,  # PostgreSQL需要额外配置
                    "cache_hit_rate": 0,  # 需要额外查询
                    "max_connections": max_connections,
                    "current_connections": current_connections,
                    "database_count": len(databases),
                    "databases": databases[:10],  # 只返回前10个数据库名
                    "db_disk_size_gb": round(db_disk_size_gb, 2)  # 数据库文件大小（GB）
                }
                
                # 确保连接正确关闭
                if cursor:
                    try:
                        cursor.close()
                    except:
                        pass
                if conn:
                    try:
                        conn.close()
                    except:
                        pass
                
                return result
            except Exception as e:
                # 确保连接正确关闭，即使出现异常
                if cursor:
                    try:
                        cursor.close()
                    except:
                        pass
                if conn:
                    try:
                        conn.close()
                    except:
                        pass
                
                error_msg = str(e)
                if isinstance(e, tuple):
                    error_msg = str(e[0]) if len(e) > 0 else str(e)
                elif hasattr(e, 'args') and len(e.args) > 0:
                    error_msg = str(e.args[0])
                return {"success": False, "error": error_msg}
        else:
            # 其他类型数据库，只检查端口连接
            try:
                s = socket.socket()
                s.settimeout(timeout)
                s.connect((host, int(port)))
                s.close()
                return {"success": True, "connection_usage": 0, "slow_queries": 0, "cache_hit_rate": 0, "database_count": 0}
            except:
                return {"success": False, "error": "无法连接到数据库"}
    except Exception as e:
        return {"success": False, "error": str(e)}

def check_database_status(db_info, thresholds):
    """根据阈值判断数据库状态"""
    if not db_info.get("success", False):
        return "异常"
    
    db_thresholds = thresholds.get("database", {})
    conn_usage = db_info.get("connection_usage", 0)
    slow_queries = db_info.get("slow_queries", 0)
    cache_hit_rate = db_info.get("cache_hit_rate", 100)
    
    # 数据库阈值检查（阈值较大，适合日常巡检）
    if conn_usage > db_thresholds.get("max_connections", 90):
        return "异常"
    # 缓存命中率阈值检查（如果为0则不检查，因为可能是MySQL 8.0没有Query Cache）
    if cache_hit_rate > 0 and cache_hit_rate < db_thresholds.get("cache_hit_rate", 70):
        return "异常"
    
    return "正常"

def _db_host_ssh_info(host):
    """取节点主机的 SSH 凭据（数据库/中间件巡检登录节点用）。
    来源：「配置管理-主机」中该 IP 的账号密码；缺失项回退到全局 SSH 配置（config.ssh）。"""
    host = (host or "").strip()
    if not host:
        return None
    try:
        ssh_cfg = (load_config().get("ssh") or {})
    except Exception:
        ssh_cfg = {}
    try:
        for h in _read_hosts_config():
            if (h.get("ip") or "").strip() == host:
                return {"host": h["ip"], "port": h.get("port", 22) or 22,
                        "username": h.get("username") or ssh_cfg.get("username") or "root",
                        "password": h.get("password") or ssh_cfg.get("password") or ""}
    except Exception:
        pass
    return None


def collect_databases():
    """收集数据库信息（整个数据库实例）"""
    config = load_config()
    thresholds = config.get("thresholds", {})
    data = []
    # 主机备份任务探测结果（自动探测写入），用于「备份是否成功」判定
    backup_map = _load_backup_status()
    
    if not os.path.exists("databases.txt"):
        return data
    
    with open("databases.txt", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            
            parts = line.split(":")
            if len(parts) >= 5:
                host, port, username, password, db_type = parts[0], parts[1], parts[2], parts[3], parts[4]
                extra = {}
                if len(parts) >= 6:
                    try:
                        extra = json.loads(parts[5].strip()) if parts[5].strip() else {}
                    except Exception:
                        extra = {}
                if not isinstance(extra, dict):
                    extra = {}

                db_info = check_database_connection(host, port, username, password, db_type)
                # 仅当实例整体不可用（宕机/连接失败）才判「异常」；深度检查发现的问题记为「警告」
                status = "异常" if not db_info.get("success", False) else "正常"
                # 深度巡检（MySQL/PG 性能与锁、Redis 主从与性能）——统一归入「数据库」类别
                deep_items = cc.check_database_deep({
                    "host": host, "port": port, "username": username,
                    "password": password, "type": db_type,
                    "extra": _db_extra_with_cluster(extra, host, port),
                    "ssh": _db_host_ssh_info(host),
                }, backup_info=backup_map.get(host),
                    slow_query_seconds=(thresholds.get("database") or {}).get("slow_query_time", 3))
                if status == "正常" and any(i.get("status") == cc.STATUS_WARN for i in deep_items):
                    status = "警告"

                data.append({
                    "host": host,
                    "port": port,
                    "type": db_type,
                    "connection_usage": db_info.get("connection_usage", 0),
                    "slow_queries": db_info.get("slow_queries", 0),
                    "cache_hit_rate": db_info.get("cache_hit_rate", 0),
                    "database_count": db_info.get("database_count", 0),
                    "db_disk_size_gb": db_info.get("db_disk_size_gb", 0),
                    "status": status,
                    "deep_items": deep_items,
                    "error": db_info.get("error", "") if not db_info.get("success", False) else ""
                })
    
    return data

# ---------- K8S ----------
def _k8s_restart_abnormal_days_from_config(cfg):
    """近 N 天内有容器重启则计为巡检异常，N 来自 k8s.restart_abnormal_days（默认 3，范围 1–365）。"""
    if not isinstance(cfg, dict):
        return 3
    try:
        d = int((cfg.get("k8s") or {}).get("restart_abnormal_days", 3) or 3)
    except (TypeError, ValueError):
        d = 3
    return max(1, min(365, d))


def _k8s_restart_count_threshold_from_config(cfg):
    """近 N 天窗口内累计重启次数达到该阈值才计为巡检异常，来自 k8s.restart_count_threshold（默认 5，范围 1–10000）。"""
    if not isinstance(cfg, dict):
        return 5
    try:
        n = int((cfg.get("k8s") or {}).get("restart_count_threshold", 5) or 5)
    except (TypeError, ValueError):
        n = 5
    return max(1, min(10000, n))


def _k8s_cert_expiry_warn_days_from_config(cfg):
    """客户端证书在 N 天内到期则参与钉钉/JSON 告警；0 表示关闭。默认 7，范围 0–365。"""
    if not isinstance(cfg, dict):
        return 7
    try:
        d = int((cfg.get("k8s") or {}).get("cert_expiry_warn_days", 7) or 7)
    except (TypeError, ValueError):
        d = 7
    return max(0, min(365, d))


def _k8s_cert_user_scope_from_config(cfg):
    """证书扫描范围：all=kubeconfig 内所有用户；admin_only=仅 admin / kubernetes-admin。"""
    if not isinstance(cfg, dict):
        return "all"
    s = str((cfg.get("k8s") or {}).get("cert_user_scope") or "all").strip().lower()
    return "admin_only" if s == "admin_only" else "all"


def _k8s_cert_user_matches_admin_scope(uname):
    """与「仅管理员证书」选项匹配的用户名（kubeconfig users[].name）。"""
    if not uname or not isinstance(uname, str):
        return False
    u = uname.strip().lower()
    return u in ("admin", "kubernetes-admin")


def _k8s_iter_user_client_cert_material(content):
    """从 kubeconfig 文本枚举 (用户名, 证书 PEM 或 DER 字节)。"""
    if not content or not str(content).strip():
        return
    text = str(content)
    try:
        import yaml
        doc = yaml.safe_load(text)
    except Exception:
        doc = None
    if isinstance(doc, dict) and isinstance(doc.get("users"), list):
        for ent in doc["users"]:
            if not isinstance(ent, dict):
                continue
            uname = (ent.get("name") or "").strip() or None
            user = ent.get("user")
            if not isinstance(user, dict):
                continue
            b64 = user.get("client-certificate-data")
            if b64:
                try:
                    raw = base64.b64decode(str(b64).replace("\n", "").replace(" ", ""), validate=False)
                    if raw:
                        yield (uname, raw)
                except Exception:
                    pass
            pem_path = user.get("client-certificate")
            if pem_path and isinstance(pem_path, str):
                path = pem_path.strip()
                if path and os.path.isfile(path):
                    try:
                        with open(path, "rb") as f:
                            pem = f.read()
                        if pem and b"CERTIFICATE" in pem:
                            yield (uname, pem)
                    except Exception:
                        pass
        return
    for m in re.finditer(r"client-certificate-data:\s*([A-Za-z0-9+/=\s]+)", text):
        block = re.sub(r"\s+", "", m.group(1))
        try:
            raw = base64.b64decode(block, validate=False)
            if raw and raw.startswith(b"\x30"):
                yield (None, raw)
        except Exception:
            pass


def _k8s_load_x509_certificate(data):
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend
    if isinstance(data, str):
        data = data.strip().encode("utf-8")
    else:
        data = bytes(data).strip()
    if not data:
        raise ValueError("empty cert")
    if data.startswith(b"-----BEGIN"):
        return x509.load_pem_x509_certificate(data, default_backend())
    return x509.load_der_x509_certificate(data, default_backend())


def _k8s_cert_not_after_utc(cert):
    t = getattr(cert, "not_valid_after_utc", None)
    if t is not None:
        if t.tzinfo is None:
            return t.replace(tzinfo=timezone.utc)
        return t.astimezone(timezone.utc)
    t = cert.not_valid_after
    if t.tzinfo is None:
        return t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc)


def _k8s_summary_cert_expiry(cfg):
    """扫描已配置 kubeconfig 中的客户端证书，返回即将到期/已过期项（供巡检摘要与钉钉告警）。"""
    warn_days = _k8s_cert_expiry_warn_days_from_config(cfg)
    user_scope = _k8s_cert_user_scope_from_config(cfg)
    out = {"warn_days": warn_days, "cert_user_scope": user_scope, "items": [], "alert_count": 0}
    if warn_days <= 0:
        return out
    try:
        import cryptography  # noqa: F401
    except Exception:
        return out
    now = _dt.now(timezone.utc)
    deadline = now + timedelta(days=warn_days)
    items = []
    for kc in (cfg.get("k8s") or {}).get("kubeconfigs") or []:
        if not isinstance(kc, dict):
            continue
        cname = (kc.get("name") or "").strip() or "unknown"
        content = kc.get("content") or ""
        seen_serial = set()
        for uname, raw in _k8s_iter_user_client_cert_material(content):
            if user_scope == "admin_only" and not _k8s_cert_user_matches_admin_scope(uname):
                continue
            try:
                cert = _k8s_load_x509_certificate(raw)
            except Exception:
                continue
            ser = int(cert.serial_number)
            dup_key = (cname, ser)
            if dup_key in seen_serial:
                continue
            seen_serial.add(dup_key)
            na = _k8s_cert_not_after_utc(cert)
            if na > deadline:
                continue
            days_left = (na.date() - now.astimezone(timezone.utc).date()).days
            items.append({
                "cluster": cname,
                "user": uname or "",
                "not_after": na.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "days_left": days_left,
            })
    out["items"] = items
    out["alert_count"] = len(items)
    return out


def _k8s_started_at_to_date(started):
    """将容器 started_at 转为本地 date（与 Pod 详情弹窗一致）。"""
    if started is None:
        return None
    try:
        if hasattr(started, "date"):
            if getattr(started, "tzinfo", None) and started.tzinfo:
                return started.astimezone().date()
            return started.date()
        s = str(started).strip()
        if not s:
            return None
        if "T" in s:
            return _dt.fromisoformat(s.replace("Z", "+00:00")).date()
        return _dt.strptime(s[:10], "%Y-%m-%d").date()
    except Exception:
        return None


def _k8s_restart_note_from_start(restart_count, started_at, restart_abnormal_days, count_threshold=5):
    """返回 (restart_days_ago, restart_note)，与前端 Pod 详情一致。
    仅当窗口内重启次数达到 count_threshold 时给出「达到异常阈值」说明。"""
    if (restart_count or 0) < 1:
        return None, None
    start_date = _k8s_started_at_to_date(started_at)
    if start_date is None:
        if (restart_count or 0) >= count_threshold:
            return None, f"重启{restart_count}次，达到异常阈值{count_threshold}次"
        return None, f"重启{restart_count}次（未达阈值{count_threshold}次）"
    days_ago = (_dt.now().date() - start_date).days
    if days_ago < restart_abnormal_days:
        if (restart_count or 0) >= count_threshold:
            return days_ago, f"{restart_abnormal_days}天内重启{restart_count}次，达到异常阈值{count_threshold}次"
        return days_ago, f"{days_ago}天前重启（{restart_count}次，未达阈值{count_threshold}次）"
    return days_ago, f"{days_ago}天前重启"


def _k8s_restarted_within_window(restart_count, started_at, restart_abnormal_days, count_threshold=5):
    """近 restart_abnormal_days 天内有重启 且 累计重启次数 >= count_threshold 才视为异常。"""
    if (restart_count or 0) < count_threshold:
        return False
    start_date = _k8s_started_at_to_date(started_at)
    if start_date is None:
        return False
    return (_dt.now().date() - start_date).days < restart_abnormal_days


# ---------- K8S 重启次数窗口统计（只统计阈值天数范围内的重启） ----------
K8S_RESTART_HISTORY_FILE = os.path.join("logs", "k8s_restart_history.json")


def _k8s_restart_history_load():
    try:
        with open(K8S_RESTART_HISTORY_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _k8s_restart_history_save(data):
    try:
        os.makedirs("logs", exist_ok=True)
        with open(K8S_RESTART_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def _k8s_record_restart_snapshot(pod_key, count, keep_days=30):
    """记录 Pod 累计重启次数快照，用于后续计算窗口内重启次数。"""
    try:
        hist = _k8s_restart_history_load()
        now = time.time()
        pts = [p for p in (hist.get(pod_key) or [])
               if isinstance(p, list) and len(p) >= 2 and float(p[0]) >= now - max(keep_days, 1) * 86400]
        pts.append([round(now, 1), int(count or 0)])
        hist[pod_key] = pts[-240:]
        _k8s_restart_history_save(hist)
    except Exception:
        pass


def _k8s_restarts_in_window(pod_key, count, last_restart_at=None, days=3):
    """窗口内（近 days 天）的重启次数。

    K8s 的 restart_count 是 Pod 生命周期累计值，这里用「累计值差分」算出窗口内次数：
    以窗口起点时刻的快照累计值为基准；无历史快照时退化为「最近一次重启是否落在窗口内」。
    """
    try:
        cur = int(count or 0)
    except (TypeError, ValueError):
        cur = 0
    if cur < 1:
        return 0
    hist = _k8s_restart_history_load()
    pts = [p for p in (hist.get(pod_key) or [])
           if isinstance(p, list) and len(p) >= 2]
    delta = 0
    if pts:
        cutoff = time.time() - max(days, 1) * 86400
        base = None
        for p in sorted(pts, key=lambda x: float(x[0])):
            if float(p[0]) <= cutoff:
                base = int(p[1])
        if base is None:
            base = int(pts[0][1])
        delta = max(0, cur - base)
    if last_restart_at is not None and cur >= 1:
        try:
            now = _dt.now(last_restart_at.tzinfo) if last_restart_at.tzinfo else _dt.now()
            if (now - last_restart_at).total_seconds() < max(days, 1) * 86400:
                delta = max(delta, 1)
        except Exception:
            pass
    return delta


def _k8s_container_has_issue(c):
    try:
        restart_th = _k8s_restart_count_threshold_from_config(load_config())
    except Exception:
        restart_th = 5
    return (
        not c.get("ready")
        or (c.get("restart_count") or 0) >= restart_th
        or (c.get("state") or "") != "Running"
        or (c.get("reason") or "").strip()
        or (c.get("message") or "").strip()
        or (c.get("last_reason") or "").strip()
        or (c.get("last_message") or "").strip()
    )


def _k8s_container_reason_text(c, last_exit_label="上次退出"):
    """与仪表盘 Pod 详情「消息」列一致的原因汇总。"""
    parts = []
    for key in ("reason", "message"):
        v = (c.get(key) or "").strip()
        if v:
            parts.append(v)
    lr = (c.get("last_reason") or "").strip()
    if lr:
        parts.append(f"{last_exit_label}: {lr}")
    lm = (c.get("last_message") or "").strip()
    if lm:
        parts.append(lm)
    note = c.get("restart_note")
    if not note and (c.get("restart_count") or 0) >= 1:
        days_ago = c.get("restart_days_ago")
        threshold = c.get("restart_abnormal_days") or 3
        if days_ago is not None:
            note = f"{threshold}天内重启过" if days_ago < threshold else f"{days_ago}天前重启"
    if note:
        parts.append(note)
    return " | ".join(parts) if parts else "-"


def _k8s_container_abnormal_text(c, container_label="容器"):
    """导出报告用：与仪表盘 Pod 详情一致的异常说明。"""
    if not _k8s_container_has_issue(c):
        return None
    reason_text = _k8s_container_reason_text(c)
    rc = int(c.get("restart_count") or 0)
    return f"{container_label} {c.get('name', '')}: {c.get('state', '')} {reason_text} (重启 {rc})".strip()


def _k8s_pod_to_entry(cluster_name, p):
    """将单个 Pod 对象转为巡检条目 dict。"""
    status = p.status
    phase = getattr(status, "phase", "") if status else ""
    container_statuses = getattr(status, "container_statuses", None) or [] if status else []
    restart_count = 0
    last_restart_at = None
    for cs in container_statuses:
        rc = getattr(cs, "restart_count", 0) or 0
        restart_count = max(restart_count, rc)
        if rc >= 1:
            state = getattr(cs, "state", None)
            running = getattr(state, "running", None) if state else None
            if running:
                started = getattr(running, "started_at", None) or getattr(running, "startedAt", None)
                if started and (last_restart_at is None or started > last_restart_at):
                    last_restart_at = started
    cfg = load_config()
    restart_abnormal_days = _k8s_restart_abnormal_days_from_config(cfg)
    count_threshold = _k8s_restart_count_threshold_from_config(cfg)
    pod_key = "%s/%s/%s" % (cluster_name, p.metadata.namespace, p.metadata.name)
    # 只统计阈值天数范围内的重启次数（累计值差分），窗口内次数达到阈值才判异常
    window_restarts = _k8s_restarts_in_window(pod_key, restart_count, last_restart_at, restart_abnormal_days)
    _k8s_record_restart_snapshot(pod_key, restart_count, max(restart_abnormal_days, 30))
    restarted_today = window_restarts >= count_threshold
    if restarted_today:
        restart_note = f"{restart_abnormal_days}天内重启{window_restarts}次，达到异常阈值{count_threshold}次"
    elif window_restarts > 0:
        restart_note = f"{restart_abnormal_days}天内重启{window_restarts}次，未达阈值{count_threshold}次"
    else:
        restart_note = f"{restart_abnormal_days}天内无重启记录"
    return {
        "cluster": cluster_name,
        "namespace": p.metadata.namespace or "",
        "name": p.metadata.name or "",
        "status": phase,
        "restart_count": window_restarts,
        "restart_count_total": restart_count,
        "last_restart_at": _k8s_safe_str(last_restart_at) if last_restart_at is not None else None,
        "restarted_today": restarted_today,
        "restart_abnormal_days": restart_abnormal_days,
        "restart_count_threshold": count_threshold,
        "restart_note": restart_note,
    }


def _k8s_item_resolve_watch(item, legacy_list):
    """根据集群项与全局遗留 watch_namespaces 解析本集群巡检范围。
    返回 None 表示巡检全部命名空间；返回 list 表示仅这些命名空间（空列表表示不巡检 Pod）。"""
    if not isinstance(item, dict):
        return None
    mode = item.get("inspect_ns_mode")
    ns_list = item.get("namespaces")
    if not isinstance(ns_list, list):
        ns_list = []
    ns_list = [str(x).strip() for x in ns_list if str(x).strip()]

    if mode == "selected":
        return ns_list

    if mode == "all":
        return None

    if mode is None or mode == "":
        if legacy_list:
            return legacy_list
        return None

    return None


def _collect_k8s_one(cluster_name, content, watch_namespaces=None):
    """用 kubernetes 模块连接单个 kubeconfig，返回该集群的 Pod 列表（带 cluster 字段）。
    watch_namespaces: None 表示巡检全部命名空间；list 表示仅所列命名空间（空列表表示不巡检任何 Pod）。"""
    if not HAS_K8S or not content:
        return []
    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".kubeconfig", prefix="ioc_")
        os.write(fd, content.encode("utf-8"))
        os.close(fd)
        fd = None
        load_kube_config(config_file=path)
        v1 = k8s_client.CoreV1Api()
        pod_items = []
        if watch_namespaces is None:
            ret = v1.list_pod_for_all_namespaces()
            pod_items = ret.items or []
        elif len(watch_namespaces) == 0:
            return []
        else:
            for ns in watch_namespaces:
                try:
                    ret = v1.list_namespaced_pod(namespace=ns)
                    pod_items.extend(ret.items or [])
                except Exception as e:
                    print(f"Error listing pods in namespace {ns!r} (cluster {cluster_name!r}): {e}")
        out = []
        for p in pod_items:
            out.append(_k8s_pod_to_entry(cluster_name, p))
        return out
    except Exception as e:
        print(f"Error collecting K8S cluster {cluster_name!r}: {e}")
        return []
    finally:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass


def collect_k8s():
    """通过 kubernetes 模块获取所有已配置集群的 Pod 列表，配置多少就巡检多少。
    每个集群可单独设置 inspect_ns_mode（all/selected）与 namespaces；兼容旧版全局 watch_namespaces。"""
    if not HAS_K8S:
        return []
    cfg = load_config()
    kubeconfigs = cfg.get("k8s", {}).get("kubeconfigs") or []
    if not isinstance(kubeconfigs, list):
        return []
    legacy_raw = cfg.get("k8s", {}).get("watch_namespaces")
    if isinstance(legacy_raw, list) and len(legacy_raw) > 0:
        legacy_list = [str(x).strip() for x in legacy_raw if str(x).strip()]
    else:
        legacy_list = []
    result = []
    for item in kubeconfigs:
        name = (item.get("name") or "").strip()
        content = (item.get("content") or "").strip()
        if not name or not content:
            continue
        wns = _k8s_item_resolve_watch(item, legacy_list)
        result.extend(_collect_k8s_one(name, content, wns))
    return result

# ---------- 组件巡检（清单：MySQL/PG/Redis/ES/Nacos/Nginx/RocketMQ/XXL-JOB/EMQX/Cassandra）----------
def _sanitize_component(item):
    if not isinstance(item, dict):
        return None
    name = (item.get("name") or "").strip()
    ctype = (item.get("type") or "").strip().lower()
    if not name or ctype not in cc.COMPONENT_TYPES:
        return None
    manual = []
    for mi in item.get("manual_items") or []:
        if isinstance(mi, dict) and (mi.get("name") or "").strip():
            manual.append({"name": mi["name"].strip(), "note": (mi.get("note") or "").strip()})
    if not manual:
        # 未指定手动项时，按《中间件与数据库运维巡检清单》自动补齐该组件的待人工确认项
        manual = [dict(x) for x in (cc.CHECKLIST_MANUAL_ITEMS.get(ctype) or [])]
    return {
        "id": (item.get("id") or uuid.uuid4().hex[:12]).strip(),
        "name": name,
        "type": ctype,
        "host": (item.get("host") or "").strip(),
        "port": str(item.get("port") or "").strip(),
        "ssh_port": str(item.get("ssh_port") or "").strip(),
        "ssh_user": (item.get("ssh_user") or "").strip(),
        "ssh_password": item.get("ssh_password") or "",
        "username": (item.get("username") or "").strip(),
        "password": item.get("password") or "",
        "enabled": bool(item.get("enabled", True)),
        "extra": item.get("extra") if isinstance(item.get("extra"), dict) else {},
        "manual_items": manual,
    }


def _migrate_db_components_to_databases():
    """历史版本把 MySQL/PostgreSQL/Redis 建成了组件，这里统一并回「数据库」类别，避免重复。"""
    try:
        cfg = load_config()
        comps = cfg.get("components")
        if not isinstance(comps, list) or not comps:
            return
        db_types = set(cc.DB_TYPES)
        moved = [c for c in comps if isinstance(c, dict) and (c.get("type") or "").strip().lower() in db_types]
        if not moved:
            return
        dbs = _read_databases_config()
        seen = {(x["host"], str(x["port"])) for x in dbs}
        for c in moved:
            host = (c.get("host") or "").strip()
            port = str(c.get("port") or "").strip()
            if not host or not port:
                continue
            key = (host, port)
            if key in seen:
                continue
            seen.add(key)
            dbs.append({
                "host": host, "port": port,
                "username": (c.get("username") or "").strip(),
                "password": c.get("password") or "",
                "type": (c.get("type") or "mysql").strip().lower(),
                "extra": c.get("extra") if isinstance(c.get("extra"), dict) else {},
            })
        _write_databases_config(dbs)
        cfg = load_config()
        cfg["components"] = [
            c for c in comps
            if isinstance(c, dict) and (c.get("type") or "").strip().lower() not in db_types
        ]
        _save_config(cfg)
        log.info("已将 %d 个数据库类组件并入数据库配置", len(moved))
    except Exception as e:
        log.warning("数据库类组件迁移失败: %s", e)


def _db_cluster_addr(host, port):
    """从中间件清单取该实例的集群内服务地址（K8s svc），供集群内深度巡检使用。"""
    try:
        for m in _read_middleware_config():
            if str(m.get("ip")) == str(host) and str(m.get("port")) == str(port):
                return {"service_host": m.get("service_host") or "",
                        "service_port": m.get("service_port") or ""}
    except Exception:
        pass
    return {}


def _db_extra_with_cluster(extra, host, port):
    """数据库扩展参数 + 集群内地址（已有值优先，不覆盖手工填写）。"""
    out = dict(extra or {})
    for k, v in _db_cluster_addr(host, port).items():
        if not out.get(k):
            out[k] = v
    return out


def _read_components_config():
    cfg = load_config()
    items = cfg.get("components")
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        s = _sanitize_component(it)
        if s:
            out.append(s)
    return out


def _write_components_config(items):
    config = load_config()
    config["components"] = [_sanitize_component(x) for x in (items or []) if _sanitize_component(x)]
    _save_config(config)


def collect_components():
    """并发巡检全部启用组件，返回含状态与巡检项明细的列表。"""
    entries = [c for c in _read_components_config() if c.get("enabled", True)]
    if not entries:
        return []
    # 注入节点主机的 SSH 凭据：组件里填的账号是业务协议账号（CQL/Kafka/EMQX 等），
    # nodetool、kafka CLI 这类命令型巡检必须用主机环境的 SSH 账号登录节点。
    try:
        ssh_defaults = (load_config().get("ssh") or {})
    except Exception:
        ssh_defaults = {}
    for e in entries:
        info = _db_host_ssh_info(e.get("host"))
        if not info:
            info = {"host": e.get("host"), "port": 22,
                    "username": ssh_defaults.get("username") or "root",
                    "password": ssh_defaults.get("password") or ""}
        e["ssh"] = info
    # 中间件清单自动派生深度巡检组件（ES/Nacos/Nginx/RocketMQ/XXL-JOB/EMQX/Kafka/Redis…）
    # 中间件清单 = 服务资产总账；深度巡检由此派生，避免"探测到却看不到/没巡检"
    DERIVED_CHECK_TYPES = ("elasticsearch", "nacos", "nginx", "kafka", "rocketmq",
                           "xxl-job", "emqx", "redis", "flink", "traefik", "rabbitmq")
    for mw in _read_middleware_config():
        ctype = _detected_service_type(mw.get("name"), mw.get("port"))
        if ctype not in DERIVED_CHECK_TYPES:
            continue
        # Elasticsearch 仅 HTTP 端口(9200)可做深度巡检；9300 是 transport 端口
        if ctype == "elasticsearch" and str(mw.get("port")) != "9200":
            continue
        dup = None
        for e in entries:
            if (str(e.get("host")) == str(mw.get("ip"))
                    and str(e.get("port")) == str(mw.get("port"))
                    and e.get("type") == ctype):
                dup = e
                break
        if dup is not None:
            # 已有同 host/port 的组件条目：只补齐集群内服务地址（凭据仍以组件自身为准，保持凭据分离）
            extra = dup.get("extra")
            if not isinstance(extra, dict):
                extra = {}
            if not extra.get("service_host") and mw.get("service_host"):
                extra["service_host"] = mw.get("service_host") or ""
                extra["service_port"] = mw.get("service_port") or ""
            dup["extra"] = extra
            continue
        entries.append({
            "id": "mw-%s-%s-%s" % (ctype, mw.get("ip"), mw.get("port")),
            "name": mw.get("name") or ("%s-%s" % (ctype, mw.get("ip"))),
            "type": ctype, "host": mw.get("ip"), "port": mw.get("port"),
            "username": mw.get("username") or "", "password": mw.get("password") or "",
            "enabled": True,
            # K8s 部署的服务：记录集群内服务地址（巡检机直连节点 IP:端口 会被拒绝）
            "extra": {"service_host": mw.get("service_host") or "",
                      "service_port": mw.get("service_port") or ""},
            "manual_items": [],
        })
    results = cc.check_components_parallel(entries)
    out = []
    for r in results:
        e = r["entry"]
        out.append({
            "id": e.get("id"),
            "name": e.get("name"),
            "type": e.get("type"),
            "host": e.get("host"),
            "port": e.get("port"),
            "status": r["status"],
            "error": (r.get("check") or {}).get("error") or "",
            "extra": e.get("extra") or {},
            "items": (r.get("check") or {}).get("items") or [],
        })
    return out


def collect_k8s_cluster_health():
    """按集群检查节点 Ready 与工作负载 Ready（清单：K8S 集群状态/工作负载状态）。"""
    cfg = load_config()
    kubeconfigs = cfg.get("k8s", {}).get("kubeconfigs") or []
    legacy_raw = cfg.get("k8s", {}).get("watch_namespaces")
    legacy_list = [str(x).strip() for x in legacy_raw if str(x).strip()] if isinstance(legacy_raw, list) else []
    out = []
    for item in kubeconfigs:
        if not isinstance(item, dict):
            continue
        name = (item.get("name") or "").strip()
        content = (item.get("content") or "").strip()
        if not name or not content:
            continue
        wns = _k8s_item_resolve_watch(item, legacy_list)
        r = cc.check_k8s_cluster(content, wns)
        status = "正常"
        if not r.get("ok"):
            status = "异常"
        else:
            nodes = r.get("nodes") or {}
            wl = r.get("workloads") or {}
            if nodes and not nodes.get("all_ready"):
                status = "异常"
            elif wl and (wl.get("not_ready") or 0) > 0:
                status = "异常"
        out.append({
            "cluster": name,
            "status": status,
            "ok": bool(r.get("ok")),
            "error": r.get("error") or "",
            "nodes": r.get("nodes"),
            "workloads": r.get("workloads"),
        })
    return out


# ---------- Nacos 配置中心：自动提取中间件/数据库管理员账号密码 ----------
NACOS_TARGET_KEYWORDS = {
    "elasticsearch": ["elasticsearch", "elastic", "es-", "es_", "es."],
    "cassandra": ["cassandra"],
    "redis": ["redis"],
    "rocketmq": ["rocketmq", "rocket-mq", "rmq"],
    "kafka": ["kafka"],
    "xxl-job": ["xxl-job", "xxljob", "xxl_job"],
    "mysql": ["mysql"],
    "postgresql": ["postgres", "pgsql"],
}
NACOS_USER_KEYS = ("username", "user", "user_name", "username", "login", "account")
NACOS_PASS_KEYS = ("password", "passwd", "pass", "pwd", "secret")


def _nacos_login(nacos_base, username, password):
    """登录 Nacos，返回 accessToken（未开启鉴权时返回空串）。"""
    if not username:
        return ""
    try:
        code, body = cc._http_json(f"{nacos_base}/nacos/v1/auth/login", timeout=6, method="POST",
                                   data={"username": username, "password": password or ""})
        return (json.loads(body) or {}).get("accessToken") or ""
    except Exception:
        return ""


def _nacos_list_configs(nacos_base, token, keyword=None, page_size=200):
    """拉取 Nacos 配置列表（含 content）。"""
    items = []
    page = 1
    while page <= 10:
        url = (f"{nacos_base}/nacos/v1/cs/configs?search=blur&dataId=&group=&appName=&config_tags="
               f"&pageNo={page}&pageSize={page_size}&tenant=")
        if token:
            url += f"&accessToken={token}"
        try:
            code, body = cc._http_json(url, timeout=10)
        except Exception:
            break
        try:
            data = json.loads(body)
        except Exception:
            break
        page_items = data.get("pageItems") if isinstance(data, dict) else None
        if not page_items:
            break
        items.extend(page_items)
        total = int(data.get("totalCount") or 0)
        if len(items) >= total or not page_items:
            break
        page += 1
    return items


def _parse_nacos_credentials(content):
    """从配置内容中解析出 username/password（支持 properties/yaml/json 常见写法）。"""
    user = pwd = ""
    if not content:
        return user, pwd
    text = str(content)
    # json 形式
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            for k, v in obj.items():
                lk = str(k).lower()
                if not user and lk.split(".")[-1] in NACOS_USER_KEYS:
                    user = str(v)
                if not pwd and lk.split(".")[-1] in NACOS_PASS_KEYS:
                    pwd = str(v)
            if user or pwd:
                return user, pwd
    except Exception:
        pass
    # properties / yaml 行解析
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        m = re.match(r"^[-]?\s*[\"']?([\w\.\-]+)[\"']?\s*[:=]\s*(.+?)\s*[,;]?$", line)
        if not m:
            continue
        key = m.group(1).lower()
        val = m.group(2).strip().strip("\"'")
        if not val or val.startswith("${") or val.startswith("#{"):
            continue
        last = key.split(".")[-1]
        if not user and last in NACOS_USER_KEYS:
            user = val
        if not pwd and last in NACOS_PASS_KEYS:
            pwd = val
    return user, pwd


def _nacos_guess_targets(content, data_id, group):
    """判断一份配置涉及哪些组件类型（按关键字）。"""
    hay = ("%s %s %s" % (data_id or "", group or "", content or "")).lower()
    hits = []
    for t, kws in NACOS_TARGET_KEYWORDS.items():
        for kw in kws:
            if kw in hay:
                hits.append(t)
                break
    return hits


def _nacos_match_host_port(content, host, port):
    """配置内容里是否出现目标 host/port（强匹配）。"""
    if not content:
        return False
    text = str(content)
    if host and str(host) in text:
        if port and (f":{port}" in text or f"/{port}" in text):
            return True
        # 仅有 host 也算弱匹配
        return True
    return False


@app.route("/api/discover/nacos-credentials", methods=["POST"])
def api_nacos_credentials():
    """从 Nacos 配置中心自动提取 ES/Cassandra/Redis/MQ/XXL-JOB/MySQL/PostgreSQL 的管理员账号密码，
    并自动回填到数据库/组件配置（减少人工填写）。"""
    data = request.get_json(silent=True) or {}
    host = (data.get("host") or "").strip()
    try:
        port = int(data.get("port") or 8848)
    except (TypeError, ValueError):
        port = 8848
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    apply_result = bool(data.get("apply", False))
    if not host:
        return jsonify({"ok": False, "error": "请填写 Nacos 地址"}), 400
    nacos_base = f"http://{host}:{port}"
    token = _nacos_login(nacos_base, username, password)
    try:
        configs = _nacos_list_configs(nacos_base, token)
    except Exception as e:
        return jsonify({"ok": False, "error": f"拉取 Nacos 配置失败: {e}"}), 500
    if not configs:
        return jsonify({"ok": False, "error": "Nacos 未返回配置（可能地址/鉴权不对，或未开启配置管理）"}), 404
    # 逐份配置解析凭据
    creds = {}   # type -> {"username":..,"password":..,"data_id":..,"group":..,"host":..}
    for it in configs:
        content = it.get("content") or ""
        data_id = it.get("dataId") or ""
        group = it.get("group") or ""
        u, p = _parse_nacos_credentials(content)
        if not u and not p:
            continue
        targets = _nacos_guess_targets(content, data_id, group)
        for t in targets:
            cur = creds.get(t)
            # 已有更强匹配（非本 host）时保留
            if cur and not _nacos_match_host_port(content, cur.get("host"), cur.get("port")):
                continue
            creds[t] = {"username": u, "password": p, "data_id": data_id,
                        "group": group, "host": host}
    # 回填：数据库与组件
    applied = []
    db_list = _read_databases_config()
    db_changed = False
    for db in db_list:
        t = (db.get("type") or "").lower()
        c = creds.get(t)
        if c and c.get("username") and not db.get("username"):
            db["username"] = c["username"]
            db["password"] = c.get("password") or db.get("password") or ""
            db_changed = True
            applied.append({"kind": "database", "type": t, "host": db.get("host"),
                            "port": db.get("port"), "from": f"{c.get('group')}/{c.get('data_id')}"})
    if db_changed and apply_result:
        _write_databases_config(db_list)
    comp_list = _read_components_config()
    comp_changed = False
    for c in comp_list:
        t = (c.get("type") or "").lower()
        cred = creds.get(t)
        if cred and cred.get("username") and not c.get("username"):
            c["username"] = cred["username"]
            c["password"] = cred.get("password") or c.get("password") or ""
            comp_changed = True
            applied.append({"kind": "component", "type": t, "host": c.get("host"),
                            "port": c.get("port"), "from": f"{cred.get('group')}/{cred.get('data_id')}"})
    if comp_changed and apply_result:
        _write_components_config(comp_list)
    return jsonify({
        "ok": True,
        "configs_scanned": len(configs),
        "extracted": [{"type": k, "username": v.get("username"), "has_password": bool(v.get("password")),
                       "from": f"{v.get('group')}/{v.get('data_id')}"} for k, v in creds.items()],
        "pending": _credential_pending_list({k: dict(v, **{"from": f"{v.get('group')}/{v.get('data_id')}"})
                                            for k, v in creds.items()}),
        "applied": applied,
        "applied_count": len(applied),
    })


def _credential_pending_list(creds):
    """构造待人工确认的凭据清单（数据库 + 组件中尚未填写账号的目标）。"""
    pending = []
    for db in _read_databases_config():
        t = (db.get("type") or "").lower()
        c = creds.get(t)
        if c and c.get("username") and not db.get("username"):
            pending.append({"kind": "database", "type": t, "host": db.get("host"),
                            "port": db.get("port"), "username": c.get("username") or "",
                            "password": c.get("password") or "",
                            "from": c.get("from") or ""})
    for comp in _read_components_config():
        t = (comp.get("type") or "").lower()
        c = creds.get(t)
        if c and c.get("username") and not comp.get("username"):
            pending.append({"kind": "component", "type": t, "host": comp.get("host"),
                            "port": comp.get("port"), "username": c.get("username") or "",
                            "password": c.get("password") or "",
                            "from": c.get("from") or ""})
    return pending


@app.route("/api/discover/apply-credentials", methods=["POST"])
def api_apply_credentials():
    """人工确认后写入凭据（从 Nacos / ConfigMap 提取的结果必须经此接口确认才生效）。"""
    try:
        data = request.get_json(silent=True) or {}
        items = data.get("items") or []
        if isinstance(items, dict):
            items = [items]
        db_list = _read_databases_config()
        comp_list = _read_components_config()
        applied = []
        for it in items:
            kind = (it.get("kind") or "").strip()
            host = (it.get("host") or "").strip()
            port = str(it.get("port") or "").strip()
            username = (it.get("username") or "").strip()
            password = it.get("password") or ""
            if not host or not username:
                continue
            if kind == "database":
                for db in db_list:
                    if db.get("host") == host and str(db.get("port")) == port:
                        db["username"] = username
                        db["password"] = password
                        applied.append({"kind": "database", "type": db.get("type"),
                                        "host": host, "port": port})
                        break
            elif kind == "component":
                for comp in comp_list:
                    if comp.get("host") == host and str(comp.get("port")) == port:
                        comp["username"] = username
                        comp["password"] = password
                        applied.append({"kind": "component", "type": comp.get("type"),
                                        "host": host, "port": port})
                        break
        _write_databases_config(db_list)
        _write_components_config(comp_list)
        return jsonify({"ok": True, "applied": applied, "applied_count": len(applied)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ---------- K8S ConfigMap：中间件/数据库凭据自动提取 ----------
# ConfigMap 键前缀 -> (组件类型, 默认端口)；端口以 CM 中的 *_PORT 为准
CM_PREFIX_TYPES = {
    "MYSQL": "mysql", "MARIADB": "mysql", "POSTGRES": "postgresql", "POSTGRESQL": "postgresql",
    "REDIS": "redis", "NACOS": "nacos", "ELASTICSEARCH": "elasticsearch", "ES": "elasticsearch",
    "OPENSEARCH": "elasticsearch", "KAFKA": "kafka", "ROCKETMQ": "rocketmq",
    "CASSANDRA": "cassandra", "EMQX": "emqx", "XXL": "xxl-job", "XXLJOB": "xxl-job",
    "MINIO": None, "MONGO": None, "MONGODB": None, "ZOO": None, "ZOOKEEPER": None,
    "H2KAFKA": "kafka", "ODDS": None, "FLINK": None, "ALARM": None, "GRAPH": None,
    "GRAFANA": None, "STARGATE": None, "LBW": None,
}
CM_TYPE_DEFAULT_PORT = {
    "mysql": 3306, "postgresql": 5432, "redis": 6379, "nacos": 8848,
    "elasticsearch": 9200, "kafka": 9092, "rocketmq": 9876, "cassandra": 9042,
    "emqx": 1883, "xxl-job": 8080,
}
CM_USER_SUFFIXES = ("_USER", "_USERNAME", "_ACCOUNT", "_USER_NAME")
CM_PASS_SUFFIXES = ("_PASSWORD", "_PASSWD", "_PASS", "_PWD", "_SECRET")
CM_HOST_SUFFIXES = ("_HOST", "_ADDR")
CM_PORT_SUFFIXES = ("_PORT",)

# ConfigMap 键名 → 服务类型；键名形如 <实例>_<服务>_KEY 时可区分同一服务的多套实例
CM_SERVICE_TYPES = {
    "MYSQL": "mysql", "MARIADB": "mysql",
    "POSTGRES": "postgresql", "POSTGRESQL": "postgresql", "PG": "postgresql",
    "REDIS": "redis", "NACOS": "nacos",
    "ELASTICSEARCH": "elasticsearch", "ES": "elasticsearch", "OPENSEARCH": "elasticsearch",
    "ROCKETMQ": "rocketmq", "KAFKA": "kafka", "CASSANDRA": "cassandra",
    "RABBITMQ": "rabbitmq", "XXL_JOB": "xxl-job", "XXLJOB": "xxl-job",
    "EMQX": "emqx", "MONGODB": "mongodb", "MONGO": "mongodb",
    "ZOOKEEPER": "zookeeper", "OPENGAUSS": "opengauss", "VASTGAUSS": "vastgauss",
    "H2KAFKA": "kafka", "FLINK": "flink",
}
# 键名末段为角色时，视为同一服务的另一套账号（MYSQL_ROOT_*、PG_SUPER_*）
CM_INSTANCE_ROLES = {"ROOT", "SUPER", "MASTER", "SLAVE", "ADMIN", "DASHBOARD", "READER", "WRITER"}


def _cm_split_base(base):
    """把 ConfigMap 键前缀拆成 (服务类型, 实例标识)。"""
    parts = [p for p in str(base or "").split("_") if p]
    for i in range(len(parts) - 1, -1, -1):
        st = CM_SERVICE_TYPES.get("_".join(parts[i:]))
        if st:
            return st, "_".join(parts[:i]).lower()
    if len(parts) >= 2 and parts[-1] in CM_INSTANCE_ROLES:
        st = CM_SERVICE_TYPES.get("_".join(parts[:-1]))
        if st:
            return st, parts[-1].lower()
    return None, ""


def _parse_configmap_credentials_multi(data):
    """解析 ConfigMap 全部键 → {服务类型: [ {instance,user,password,host,port,keys,label} ]}。

    同一服务类型可能有多套实例（如 REDIS_* 与 UBMP_REDIS_*、MYSQL_* 与 MYSQL_ROOT_*），
    这里按 instance 全部保留，交由调用方按端口/名称匹配或让用户选择。
    """
    groups = {}
    suffix_kinds = ([(s, "user") for s in CM_USER_SUFFIXES]
                     + [(s, "password") for s in CM_PASS_SUFFIXES]
                     + [(s, "host") for s in CM_HOST_SUFFIXES]
                     + [(s, "port") for s in CM_PORT_SUFFIXES])
    for key, value in (data or {}).items():
        k = str(key).strip().upper()
        v = "" if value is None else str(value).strip()
        if not k or not v:
            continue
        base = kind = None
        for suf, kd in suffix_kinds:
            if k.endswith(suf):
                base, kind = k[: -len(suf)], kd
                break
        if base is None:
            continue
        service, instance = _cm_split_base(base)
        if not service:
            continue
        # 按 (服务类型, 实例, 键前缀) 分组：ES_* 与 OPENSEARCH_* 同属 elasticsearch 但属不同实例
        g = groups.setdefault((service, instance, base), {
            "service": service, "instance": instance, "prefix": base,
            "user": "", "password": "",
            "host": "", "port": "", "keys": []})
        g["keys"].append(k)
        if kind in ("user", "password", "host", "port"):
            g[kind] = v
    out = {}
    for (service, instance, base), g in groups.items():
        if not g["user"] and not g["password"]:
            continue
        # 实例标识：优先用前缀（区分 ES / OPENSEARCH 这类同类型多前缀），否则用键前缀体现
        disp = instance or (base.lower() if base.lower() != service else "")
        g["instance"] = disp
        g["label"] = "%s%s" % (service, ("[%s]" % disp) if disp else "")
        out.setdefault(service, []).append(g)
    for service in out:
        out[service].sort(key=lambda g: (g.get("instance") or ""))
    return out


def _k8s_cm_credentials_by_service(namespace="space", name="common-env-middleware", cluster_name=None):
    """读取 ConfigMap 并按服务类型汇总凭据候选（同名服务多实例全部保留）。"""
    raw, err = _k8s_read_configmap(namespace, name, cluster_name)
    if not raw:
        return {}, err
    parsed = _parse_configmap_credentials_multi(raw)
    for service, items in parsed.items():
        for g in items:
            g["source"] = "ConfigMap %s/%s" % (namespace, name)
    return parsed, None


def _k8s_read_configmap(namespace, name, cluster_name=None):
    """从已配置的 kubeconfig 读取 ConfigMap 的 data（键值对）。"""
    try:
        from kubernetes import client as k8s_client
        from kubernetes.config import load_kube_config
    except ImportError:
        return None, "未安装 kubernetes 模块"
    cfg = load_config()
    k8s_cfg = _read_k8s_config()
    kcs = k8s_cfg.get("kubeconfigs") or []
    if not kcs:
        return None, "尚未配置 K8S 集群（kubeconfig）"
    last_err = ""
    for kc in kcs:
        if cluster_name and (kc.get("name") or "") != cluster_name:
            continue
        content = kc.get("content") or ""
        if not content:
            continue
        # 集群证书缺少 AKI 等扩展时 Python 客户端会校验失败：自动降级为跳过证书校验重试
        for candidate in (content, _k8s_force_skip_verify(content)):
            path = None
            try:
                fd, path = tempfile.mkstemp(suffix=".kubeconfig")
                os.write(fd, candidate.encode("utf-8"))
                os.close(fd)
                load_kube_config(config_file=path)
                api = k8s_client.CoreV1Api()
                cm = api.read_namespaced_config_map(name, namespace)
                data = {}
                data.update(cm.data or {})
                data.update(cm.binary_data or {})
                return data, None
            except Exception as e:
                last_err = str(e)
            finally:
                if path and os.path.exists(path):
                    try:
                        os.remove(path)
                    except Exception:
                        pass
    return None, last_err or "未找到匹配的集群或 ConfigMap 不存在"


def _parse_configmap_credentials(data):
    """把 ConfigMap 的键值对解析成 {类型/前缀: {host, port, user, password}}。"""
    groups = {}
    for key, value in (data or {}).items():
        k = str(key).strip().upper()
        v = "" if value is None else str(value).strip()
        if not k or not v:
            continue
        matched_prefix = None
        matched_suffix = None
        for suf in CM_PASS_SUFFIXES:
            if k.endswith(suf):
                matched_prefix = k[: -len(suf)]
                matched_suffix = "password"
                break
        if not matched_prefix:
            for suf in CM_USER_SUFFIXES:
                if k.endswith(suf):
                    matched_prefix = k[: -len(suf)]
                    matched_suffix = "user"
                    break
        if not matched_prefix:
            continue
        g = groups.setdefault(matched_prefix, {})
        g[matched_suffix] = v
        # 端口/主机
        for suf in ("_PORT", "_HOST"):
            if k.endswith(suf):
                base = k[: -len(suf)]
                if base == matched_prefix:
                    g["port" if suf == "_PORT" else "host"] = v
    out = {}
    for prefix, g in groups.items():
        if not g.get("password") and not g.get("user"):
            continue
        ctype = CM_PREFIX_TYPES.get(prefix)
        port = None
        try:
            if g.get("port"):
                port = int(str(g["port"]).strip())
        except (TypeError, ValueError):
            port = None
        if not port and ctype:
            port = CM_TYPE_DEFAULT_PORT.get(ctype)
        out[prefix] = {
            "type": ctype,
            "port": port,
            "host": g.get("host") or "",
            "user": g.get("user") or "",
            "password": g.get("password") or "",
        }
    return out


@app.route("/api/discover/k8s-configmap-credentials", methods=["POST"])
def api_k8s_configmap_credentials():
    """从 K8S ConfigMap（如 space/common-env-middleware）自动提取中间件/数据库账号密码并回填。"""
    data = request.get_json(silent=True) or {}
    namespace = (data.get("namespace") or "space").strip() or "space"
    name = (data.get("name") or "common-env-middleware").strip() or "common-env-middleware"
    cluster_name = (data.get("cluster") or "").strip()
    apply_result = bool(data.get("apply", False))
    raw, err = _k8s_read_configmap(namespace, name, cluster_name)
    if raw is None:
        return jsonify({"ok": False, "error": err or "读取 ConfigMap 失败"}), 404
    groups = _parse_configmap_credentials(raw)
    if not groups:
        return jsonify({"ok": False, "error": f"ConfigMap {namespace}/{name} 中未解析到账号密码类配置项"}), 404
    applied = []
    # 回填数据库（按类型 + 端口匹配）
    db_list = _read_databases_config()
    db_changed = False
    for db in db_list:
        t = (db.get("type") or "").lower()
        try:
            dport = int(str(db.get("port") or 0))
        except (TypeError, ValueError):
            dport = 0
        hit = None
        for prefix, g in groups.items():
            if g.get("type") != t:
                continue
            if g.get("port") and dport and int(g["port"]) != dport:
                continue
            if not g.get("password"):
                continue
            hit = g
            break
        if hit and not db.get("username"):
            db["username"] = hit.get("user") or ""
            db["password"] = hit.get("password") or ""
            db_changed = True
            applied.append({"kind": "database", "type": t, "host": db.get("host"),
                            "port": db.get("port"), "from": f"{namespace}/{name}:{prefix}"})
    if db_changed and apply_result:
        _write_databases_config(db_list)
    # 回填组件
    comp_list = _read_components_config()
    comp_changed = False
    for c in comp_list:
        t = (c.get("type") or "").lower()
        try:
            cport = int(str(c.get("port") or 0))
        except (TypeError, ValueError):
            cport = 0
        hit = None
        for prefix, g in groups.items():
            if g.get("type") != t:
                continue
            if g.get("port") and cport and int(g["port"]) != cport:
                continue
            if not g.get("password"):
                continue
            hit = g
            break
        if hit and not c.get("username"):
            c["username"] = hit.get("user") or ""
            c["password"] = hit.get("password") or ""
            comp_changed = True
            applied.append({"kind": "component", "type": t, "host": c.get("host"),
                            "port": c.get("port"), "from": f"{namespace}/{name}:{prefix}"})
    if comp_changed and apply_result:
        _write_components_config(comp_list)
    # 回填中间件（ES/Nacos 等已迁入中间件类别，此前凭据回填不到）
    mw_list = _read_middleware_config()
    mw_changed = False
    for m in mw_list:
        ctype = _middleware_type_of(m.get("name"), m.get("port"))
        if not ctype:
            continue
        try:
            mport = int(str(m.get("port") or 0))
        except (TypeError, ValueError):
            mport = 0
        hit = None
        for prefix, g in groups.items():
            if g.get("type") != ctype:
                continue
            if g.get("port") and mport and int(g["port"]) != mport:
                continue
            if not g.get("password"):
                continue
            hit = g
            break
        if hit and not m.get("username"):
            m["username"] = hit.get("user") or ""
            m["password"] = hit.get("password") or ""
            mw_changed = True
            applied.append({"kind": "middleware", "type": ctype, "host": m.get("ip"),
                            "port": m.get("port"), "from": f"{namespace}/{name}:{prefix}"})
    if mw_changed and apply_result:
        _write_middleware_config(mw_list)
    return jsonify({
        "ok": True,
        "configmap": f"{namespace}/{name}",
        "keys_scanned": len(raw or {}),
        "extracted": [{"prefix": k, "type": v.get("type"), "port": v.get("port"),
                       "user": v.get("user"), "has_password": bool(v.get("password"))}
                      for k, v in groups.items()],
        "pending": _credential_pending_list({v.get("type"): {"username": v.get("user") or "",
                                                            "password": v.get("password") or "",
                                                            "from": f"{namespace}/{name}:{k}"}
                                            for k, v in groups.items() if v.get("type")}),
        "applied": applied,
        "applied_count": len(applied),
    })


# ---------- 自动探测 ----------
# 常见监听端口 -> 服务名
SERVICE_PORT_GUESS = cc.SERVICE_PORT_GUESS
# 留空时使用的默认扫描端口集
DEFAULT_SCAN_PORTS = [
    22, 80, 443, 2181, 2379, 3306, 5432, 6379, 6443, 8080, 8081, 8443,
    8848, 9042, 9200, 9300, 9876, 10911, 15672, 18083, 27017, 5000, 10250,
    # 补充：Redis 常见非标端口、Cassandra 其它端口、MQ/Flink/Nacos/XXL-JOB/EMQX/Kuboard
    33060, 7000, 7001, 9160, 9092, 9090, 1883, 8082, 6123, 9000, 18080,
    10909, 10912, 5557, 18081, 16379, 36379, 6380, 5672, 3000, 8086,
]
# K8S 基础设施端口：不导入为中间件（K8S 经 kubeconfig 巡检）
K8S_INFRA_PORTS = {6443, 2379, 2380, 10248, 10249, 10250, 10255, 10256, 10257, 10258, 10259}
DB_PORT_TYPES = {3306: "mysql", 33060: "mysql", 5432: "postgresql", 6379: "redis",
                 16379: "redis", 36379: "redis", 6380: "redis"}
COMPONENT_PORT_TYPES = {9200: "elasticsearch", 8848: "nacos", 18083: "emqx"}
# 业务上归入「数据库」的中间件（不再出现在中间件清单/页签）
DB_LIKE_MIDDLEWARE = {"mysql", "mariadb", "cassandra"}
# 探测到的服务名 → 组件/数据库类型（名称优先于端口判定）
SERVICE_NAME_TYPES = {
    "mysql": "mysql", "mariadb": "mysql", "cassandra": "cassandra",
    "postgresql": "postgresql", "postgres": "postgresql",
    "redis": "redis", "redis sentinel": "redis",
    "nacos": "nacos", "elasticsearch": "elasticsearch", "es transport": "elasticsearch",
    "rocketmq": "rocketmq", "rocketmq broker": "rocketmq",
    "rocketmq nameserver": "rocketmq", "rocketmq dashboard": "rocketmq",
    "xxl-job": "xxl-job", "emqx": "emqx", "emqx mqtt": "emqx",
    "kafka": "kafka", "nginx": "nginx", "flink": "flink", "kuboard": "kuboard",
    "traefik": "traefik", "rabbitmq": "rabbitmq", "rabbit mq": "rabbitmq",
}
# ES transport 端口：与 9200 同一实例，不单独导入
TRANSPORT_ONLY_PORTS = {9300}
# 按进程特征识别到的服务，其默认端口（用于无法从监听端口取得时的归类）
SERVICE_DEFAULT_PORTS = {
    "redis": 6379, "flink": 8081, "nacos": 8848, "xxl-job": 8080, "emqx": 1883,
    "kuboard": 18080, "kafka": 9092, "rocketmq": 9876, "cassandra": 9042,
    "elasticsearch": 9200, "mysql": 3306, "postgresql": 5432,
}


def _detected_service_type(name, port=None):
    """根据探测到的服务名（优先）或端口（兜底）判定组件/数据库类型。"""
    low = (name or "").strip().lower()
    if low:
        for key, stype in SERVICE_NAME_TYPES.items():
            if key in low:
                return stype
    try:
        p = int(str(port or 0))
    except (TypeError, ValueError):
        p = 0
    if p in DB_PORT_TYPES:
        return DB_PORT_TYPES[p]
    if p in COMPONENT_PORT_TYPES:
        return COMPONENT_PORT_TYPES[p]
    return None
KUBECONFIG_REMOTE_CMD = (
    'for f in /root/.kube/config /etc/kubernetes/admin.conf '
    '/etc/rancher/k3s/k3s.yaml /home/*/.kube/config; do '
    'if [ -f "$f" ]; then echo "===FILE:$f"; cat "$f" 2>/dev/null; break; fi; done'
)


def _ssh_exec(ip, port, username, password, cmd, timeout=25):
    """SSH 执行命令，返回 (ok, output, error)。"""
    if not HAS_PARAMIKO:
        return False, "", "未安装 paramiko"
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(hostname=ip, port=int(port), username=username or "root", password=password or "",
                    timeout=10, look_for_keys=False, allow_agent=False)
        _, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        code = stdout.channel.recv_exit_status()
        ssh.close()
        return (code == 0 or bool(out)), out, err
    except Exception as e:
        return False, "", str(e)


def _resolve_k8s_servers(ssh_host, ssh_port, username, password, body):
    """把 kubeconfig 里的域名 server 替换为在源主机上解析出的 IP（域名在集群外不可解析）。"""
    changed = body
    for m in re.finditer(r"server:\s*(https?://)([^/:\s]+):(\d+)", body):
        scheme, host, port = m.group(1), m.group(2), m.group(3)
        if re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
            continue
        ok, out, _ = _ssh_exec(ssh_host, ssh_port, username, password, f"getent hosts {host} | head -1", timeout=12)
        ip = out.split()[0] if (ok and out.strip()) else ""
        if ip:
            changed = changed.replace(f"{scheme}{host}:{port}", f"{scheme}{ip}:{port}")
    return changed


def _k8s_force_skip_verify(content):
    """TLS 主机名校验失败时的降级：跳过证书校验并移除 CA 数据（二者并存会导致 kubeconfig 加载失败）。
    用 yaml 模块正规改写，避免缩进/换行破坏结构。"""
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


def _k8s_works(content):
    """用 kubeconfig 试连集群，返回 (ok, error)。"""
    try:
        r = cc.check_k8s_cluster(content, None)
        return bool(r.get("ok")), r.get("error") or ""
    except Exception as e:
        return False, str(e)


def _tls_error(err):
    low = (err or "").lower()
    return "ssl" in low or "certificate" in low or "verify" in low or "hostname mismatch" in low


def _parse_kubeconfig_name(content):
    """从 kubeconfig 文本解析集群名；失败返回 None。"""
    try:
        import yaml
        doc = yaml.safe_load(content) or {}
        clusters = doc.get("clusters") or []
        for c in clusters:
            n = (c.get("name") or "").strip()
            if n:
                return n
    except Exception:
        pass
    return None


# 进程/命令关键字 -> 中间件名称（自动探测时用于识别端口背后是什么服务）
PROCESS_SERVICE_NAMES = {
    "kube-apiserver": "K8S API Server", "kube-scheduler": "K8S Scheduler",
    "kube-controller-manager": "K8S Controller", "etcd": "etcd",
    "kubelet": "K8S Kubelet", "kube-proxy": "K8S Proxy",
    "calico": "Calico", "flannel": "Flannel", "coredns": "CoreDNS",
    "nginx": "Nginx", "httpd": "Apache HTTP", "apache2": "Apache HTTP",
    "sshd": "SSH", "mysqld": "MySQL", "mariadbd": "MariaDB",
    "postgres": "PostgreSQL", "postmaster": "PostgreSQL",
    "redis-server": "Redis", "redis-sentinel": "Redis Sentinel",
    "elasticsearch": "Elasticsearch", "nacos": "Nacos", "emqx": "EMQX",
    "cassandra": "Cassandra", "kafka": "Kafka", "zookeeper": "ZooKeeper",
    "rocketmq": "RocketMQ", "xxl-job": "XXL-JOB", "rabbitmq": "RabbitMQ",
    "mongodb": "MongoDB", "memcached": "Memcached", "consul": "Consul",
    "grafana": "Grafana", "docker-proxy": "Docker 端口映射",
    "dockerd": "Docker 引擎", "containerd": "containerd",
    # 补充识别（此前缺失，导致 redis/flink/kuboard 等未被识别）
    "flink-kubernetes-operator": "Flink", "org.apache.flink": "Flink",
    "flink-dispatcher": "Flink", "flink-web": "Flink",
    "kuboard": "Kuboard", "redis-sentinel": "Redis Sentinel",
    "redis-stack": "Redis", "valkey": "Redis",
    "nacos-server": "Nacos", "nacos-naming": "Nacos",
    "emqx-broker": "EMQX", "ekka": "EMQX",
    "xxl-job-admin": "XXL-JOB", "xxl_job": "XXL-JOB",
    "rocketmq-namesrv": "RocketMQ", "rocketmq-broker": "RocketMQ",
    "rocketmq-dashboard": "RocketMQ Dashboard",
    "kafka-server": "Kafka", "kafka_2": "Kafka",
    "zookeeper-server": "ZooKeeper",
}


def _service_name_from_cmd(cmd, port, docker_map=None):
    """根据进程命令行推断中间件名称；识别不出返回空串（不导入）。
    数据监控类进程（node-exporter / prometheus 等）不属于业务中间件，同样返回空串。"""
    c = (cmd or "").strip()
    low = c.lower()
    if not c:
        return cc.SERVICE_PORT_GUESS.get(port, "")
    if cc._is_monitoring_name(c):
        return ""
    # Docker 端口映射：反查容器名/镜像名
    if "docker-proxy" in low:
        m = re.search(r"-{1,2}host-port[= ](\d+)", c)
        hp = int(m.group(1)) if m else port
        info = (docker_map or {}).get(hp)
        if info:
            cname, image = info
            label = (image or "").split(":")[0].strip() or (cname or "").strip()
            if label and cname and label != cname:
                return f"{label}"
            return label
        return ""
    for key, label in PROCESS_SERVICE_NAMES.items():
        if key in low:
            return label
    # Java 应用：取 jar 名（去掉版本号）
    m = re.search(r"([\w\-\.]+\.jar)", c, re.I)
    if m:
        jar = os.path.basename(m.group(1))
        jar = re.sub(r"[-_]?v?\d[\d\._]*\.jar$", "", jar, flags=re.I)
        return jar or ""
    # 脚本应用：取所在目录名（比文件名更可辨识）
    if low.startswith(("python", "node", "sh", "bash", "perl", "ruby")):
        m = re.search(r"([\w\-]+)/([\w\-]+\.(?:py|js|sh|pl|rb))", c)
        if m:
            return m.group(1)
        m = re.search(r"([\w\-]+\.(?:py|js|sh|pl|rb))", c, re.I)
        if m:
            return os.path.basename(m.group(1))
    return cc.SERVICE_PORT_GUESS.get(port, "")


def _parse_docker_ps_map(lines):
    """解析 docker ps 输出，建立 宿主机端口 -> (容器名, 镜像名)。"""
    mp = {}
    started = False
    for ln in lines:
        if ln.startswith("===DOCKER==="):
            started = True
            continue
        if not started or "|" not in ln:
            continue
        seg = ln.split("|")
        if len(seg) < 3:
            continue
        cname, image, ports = seg[0].strip(), seg[1].strip(), seg[2].strip()
        for part in ports.split(","):
            part = part.strip()
            if "->" not in part:
                continue
            left = part.split("->")[0]
            hp = left.rsplit(":", 1)[-1]
            if hp.isdigit():
                mp.setdefault(int(hp), (cname, image))
    return mp


# K8S 体系组件由 K8S 巡检覆盖，不计入中间件
K8S_INFRA_NAME_KEYS = ("K8S ", "etcd", "Calico", "Flannel", "CoreDNS",
                       "kubelet", "kube-proxy", "kube-apiserver")


def _is_generic_mw_name(name):
    """无名中间件（空或 'TCP 12345' 这类占位名）：不展示、不巡检。"""
    n = (name or "").strip()
    if not n:
        return True
    return bool(re.match(r"^TCP\s*\d+$", n, re.I))


# ---------- 主机计划任务 / 数据库备份探测 ----------
BACKUP_TASK_KEYWORDS = (
    "mysqldump", "pg_dump", "xtrabackup", "mysqlpump", "mariadb-dump",
    "mysql_backup", "pg_backup", "backup.sh", "backup.sh", "dump.sh", "_backup",
)
BACKUP_STATUS_FILE = os.path.join("logs", "backup_status.json")


def _load_backup_status():
    """读取各主机的备份任务探测结果。"""
    try:
        if os.path.isfile(BACKUP_STATUS_FILE):
            with open(BACKUP_STATUS_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def _save_backup_status(data):
    try:
        os.makedirs(os.path.dirname(BACKUP_STATUS_FILE) or ".", exist_ok=True)
        with open(BACKUP_STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _looks_like_backup_task(line):
    """判断一行计划任务是否为数据库备份任务。"""
    low = line.lower()
    if not low.strip() or low.lstrip().startswith("#"):
        return False
    if any(k in low for k in BACKUP_TASK_KEYWORDS):
        return True
    if "备份" in line:
        return True
    for tok in low.replace("&&", " ").replace(";", " ").split():
        tok = tok.strip("'\"")
        if "/" in tok and any(k in tok for k in ("backup", "dump", "bak_", "_bak", ".bak")):
            return True
    return False


def _extract_backup_scripts(cron_lines):
    """从 cron 行中提取备份脚本路径。"""
    scripts = []
    for ln in cron_lines:
        if not _looks_like_backup_task(ln):
            continue
        for tok in ln.replace("&&", " ").replace(";", " ").split():
            tok = tok.strip("'\"")
            if tok.startswith("/") and ("/" in tok[1:]) and (
                tok.endswith(".sh") or tok.endswith(".py") or tok.endswith(".bash")
            ):
                if tok not in scripts:
                    scripts.append(tok)
    return scripts


def _probe_host_backup_tasks(ssh_host, ssh_port, username, password):
    """探测主机上的数据库备份计划任务，并判断今天/昨天是否备份成功。
    返回 {"tasks":[{cron,script,status,files,logs,detail}], "checked_at": str}"""
    result = {"tasks": [], "checked_at": _dt.now().strftime("%Y-%m-%d %H:%M:%S")}
    cron_cmd = (
        "{ crontab -l 2>/dev/null; "
        "for f in /etc/cron.d/* /etc/crontab /var/spool/cron/*; do "
        "[ -f \"$f\" ] && echo \"#FILE:$f\" && cat \"$f\"; done; "
        "systemctl list-timers --all --no-pager --no-legend 2>/dev/null | head -20; } "
        "| grep -vE '^\\s*$'"
    )
    ok, out, _ = _ssh_exec(ssh_host, ssh_port, username, password, cron_cmd, timeout=20)
    if not ok or not out:
        return result
    cron_lines = [x.strip() for x in out.splitlines() if x.strip() and not x.strip().startswith("#FILE:")]
    scripts = _extract_backup_scripts(cron_lines)
    if not scripts:
        return result
    # 一次性：在每个备份脚本所在目录内查找近两天（今天/昨天）产生的备份产物
    # 说明：备份产物常在脚本目录下的相对子目录（如 backup/、data-bak/），甚至是指向别处的软链，
    #      因此用 find -L 跟随软链在脚本目录内查找最可靠。
    eval_parts = []
    for s in scripts[:8]:
        d = os.path.dirname(s) or "."
        eval_parts.append(
            f"echo \"===DIR:{d}\"; cd '{d}' 2>/dev/null && "
            f"find -L . -maxdepth 3 -type f -newermt '-2 days' -printf '%TY-%Tm-%Td %TH:%TM %p\\n' 2>/dev/null | "
            f"grep -Ei '\\.(sql|gz|tgz|zip|tar|bak|dump|dat|db)$|/(backup|dump|bak)/' | "
            f"grep -Evi '\\.(ibd|frm|myd|myi|par|pid|sock|err|cswf)$' | head -8"
        )
    files_by_dir = {}
    if eval_parts:
        ok2, out2, _ = _ssh_exec(ssh_host, ssh_port, username, password, "; ".join(eval_parts), timeout=45)
        if ok2 and out2:
            cur_dir = None
            for ln in out2.splitlines():
                if ln.startswith("===DIR:"):
                    cur_dir = ln.split(":", 1)[1].strip()
                    files_by_dir.setdefault(cur_dir, [])
                    continue
                if cur_dir and ln.strip():
                    files_by_dir[cur_dir].append(ln.strip()[:200])
    today = _dt.now().date()
    yesterday = today - timedelta(days=1)
    for ln in cron_lines:
        if not _looks_like_backup_task(ln):
            continue
        scripts_hit = _extract_backup_scripts([ln])
        status = "未知"
        detail = "未找到近两天的备份产物，请人工确认"
        files = []
        for s in scripts_hit:
            d = os.path.dirname(s) or "."
            for f in files_by_dir.get(d, []):
                parts = f.split(" ", 2)
                if len(parts) < 2:
                    continue
                try:
                    fd = _dt.strptime(parts[0], "%Y-%m-%d").date()
                except Exception:
                    continue
                if fd in (today, yesterday):
                    files.append(f"{parts[0]} {parts[1]} {d}/{parts[2] if len(parts) > 2 else ''}".strip())
        if files:
            # 优先展示真正的备份产物（路径含 backup/dump 目录或典型备份后缀）
            files.sort(key=lambda f: (0 if ("/backup/" in f or "/dump/" in f or ".sql" in f
                                           or f.endswith((".gz", ".tgz", ".tar", ".zip", ".dat"))) else 1))
            status = "成功"
            detail = "今天/昨天有备份产出：%s" % files[0]
        elif scripts_hit:
            status = "未备份"
            detail = "未发现今天/昨天的备份产物（最近两天无新文件），请人工确认"
        result["tasks"].append({
            "cron": ln[:200],
            "script": scripts_hit[0] if scripts_hit else "",
            "status": status,
            "files": files[:3],
            "detail": detail,
        })
    return result


def _parse_targets(spec):
    """解析探测目标：支持逗号分隔、单 IP、CIDR（a.b.c.d/nn）、末段范围（a.b.c.1-50 或 a.b.c.1-a.b.c.50）。"""
    import ipaddress as _ipaddr
    ips = []
    for part in re.split(r"[,\s;，；]+", str(spec or "").strip()):
        part = part.strip()
        if not part:
            continue
        if "/" in part:
            try:
                net = _ipaddr.ip_network(part, strict=False)
                if net.num_addresses > 2:
                    ips.extend(str(x) for x in net.hosts())
                else:
                    ips.append(str(net.network_address))
            except ValueError:
                continue
        elif "-" in part:
            left, _, right = part.partition("-")
            left, right = left.strip(), right.strip()
            try:
                l_oct = left.split(".")
                if "." in right:
                    start, end = int(l_oct[3]), int(right.split(".")[3])
                else:
                    start, end = int(l_oct[3]), int(right)
                base = ".".join(l_oct[:3])
                if 0 <= start <= end <= 255:
                    ips.extend(f"{base}.{i}" for i in range(start, end + 1))
            except (ValueError, IndexError):
                continue
        else:
            ips.append(part)
    seen, out = set(), []
    for x in ips:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out[:4096]


def _probe_tcp(ip, port, timeout=1.0):
    try:
        with socket.create_connection((ip, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


@app.route("/api/discover/scan", methods=["POST"])
def api_discover_scan():
    """端口扫描：内置常用中间件/数据库端口与类型猜测。"""
    data = request.get_json(silent=True) or {}
    ips = _parse_targets(data.get("targets"))
    raw_ports = data.get("ports")
    if isinstance(raw_ports, str):
        ports = [int(x) for x in re.split(r"[,\s]+", raw_ports) if x.strip().isdigit()]
    elif isinstance(raw_ports, list):
        ports = []
        for x in raw_ports:
            try:
                ports.append(int(x))
            except (TypeError, ValueError):
                continue
    else:
        ports = []
    if not ports:
        ports = list(DEFAULT_SCAN_PORTS)
    ports = sorted(set(p for p in ports if 1 <= p <= 65535))
    if not ips or not ports:
        return jsonify({"error": "请填写探测范围与端口", "results": []}), 400
    try:
        timeout = min(5.0, float(data.get("timeout") or 1.0))
    except (TypeError, ValueError):
        timeout = 1.0
    pairs = [(ip, p) for ip in ips for p in ports]

    def _probe(ip, p):
        if _probe_tcp(ip, p, timeout):
            return {"ip": ip, "port": p, "service": cc.SERVICE_PORT_GUESS.get(p, f"TCP {p}")}

    results = []
    with ThreadPoolExecutor(max_workers=min(256, len(pairs))) as ex:
        for fut in as_completed([ex.submit(_probe, ip, p) for ip, p in pairs]):
            r = fut.result()
            if r:
                results.append(r)
    results.sort(key=lambda x: (x["ip"], x["port"]))
    return jsonify({"results": results, "scanned": len(pairs)})


@app.route("/api/discover/ssh", methods=["POST"])
def api_discover_ssh():
    """主机探测：SSH 端口连通 + 账号密码登录 + 主机名/系统信息。密码由用户在页面填写。"""
    data = request.get_json(silent=True) or {}
    ips = _parse_targets(data.get("targets"))
    if not ips:
        return jsonify({"error": "请填写探测范围", "results": []}), 400
    try:
        port = int(data.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    try:
        timeout = min(10, int(data.get("timeout") or 5))
    except (TypeError, ValueError):
        timeout = 5
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not HAS_PARAMIKO:
        return jsonify({"error": "未安装 paramiko，无法 SSH 探测", "results": []}), 503

    def _probe(ip):
        base = {"ip": ip, "port": port, "reachable": False, "ok": False, "hostname": "", "os": "", "error": ""}
        if not _probe_tcp(ip, port, timeout=min(3, timeout)):
            base["error"] = "SSH 端口不可达"
            return base
        base["reachable"] = True
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(hostname=ip, port=port, username=username or "root", password=password,
                        timeout=timeout, look_for_keys=False, allow_agent=False)
            try:
                _, o, _ = ssh.exec_command("hostname", timeout=6)
                base["hostname"] = o.read().decode("utf-8", "replace").strip()
            except Exception:
                pass
            try:
                _, o, _ = ssh.exec_command("(head -1 /etc/os-release 2>/dev/null) || uname -r", timeout=6)
                base["os"] = o.read().decode("utf-8", "replace").strip()
            except Exception:
                pass
            ssh.close()
            base["ok"] = True
            base["username"] = username
            # 计划任务里的数据库备份（今天/昨天是否成功）
            try:
                base["backup"] = _probe_host_backup_tasks(ip, port, username, password)
            except Exception as e:
                base["backup"] = {"tasks": [], "error": str(e)}
        except Exception as e:
            base["error"] = _host_format_ssh_exception(e)
        return base

    results = []
    with ThreadPoolExecutor(max_workers=min(64, len(ips))) as ex:
        for fut in as_completed([ex.submit(_probe, ip) for ip in ips]):
            results.append(fut.result())
    results.sort(key=lambda x: x["ip"])
    # 备份任务探测结果落盘（供数据库「备份是否成功」判定）
    bk_all = _load_backup_status()
    changed = False
    for r in results:
        if r.get("ok") and r.get("backup"):
            bk_all[r["ip"]] = r["backup"]
            changed = True
    if changed:
        _save_backup_status(bk_all)
    return jsonify({"results": results})


@app.route("/api/discover/k8s", methods=["POST"])
def api_discover_k8s():
    """K8S 探测：先扫本机 kubeconfig；填了探测范围与 SSH 账号密码则逐台到目标机上找。"""
    data = request.get_json(silent=True) or {}
    results = []
    # 本机模式
    paths = []
    env = os.environ.get("KUBECONFIG")
    if env:
        paths.extend([p for p in env.split(os.pathsep) if p])
    paths += [
        os.path.expanduser("~/.kube/config"),
        "/root/.kube/config",
        "/etc/kubernetes/admin.conf",
        "/etc/rancher/k3s/k3s.yaml",
    ]
    seen, results = set(), []
    for p in paths:
        if not p or p in seen:
            continue
        seen.add(p)
        if not os.path.isfile(p):
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            continue
        clusters = []
        try:
            import yaml
            doc = yaml.safe_load(content) or {}
            for c in doc.get("clusters") or []:
                cn = (c.get("name") or "").strip()
                srv = (((c.get("cluster") or {}).get("server")) or "").strip()
                if cn or srv:
                    clusters.append({"name": cn, "server": srv})
        except Exception:
            for m in re.finditer(r"server:\s*(\S+)", content):
                clusters.append({"name": "", "server": m.group(1)})
        results.append({"host": "", "path": p, "clusters": clusters})
    if results:
        return jsonify({"results": results})
    # SSH 模式：到目标机上找 kubeconfig
    ips = _parse_targets(data.get("targets"))
    if not ips:
        return jsonify({"results": []})
    try:
        port = int(data.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    username = (data.get("username") or "root").strip()
    password = data.get("password") or ""

    def _probe(ip):
        ok, out, _ = _ssh_exec(ip, port, username, password, KUBECONFIG_REMOTE_CMD, timeout=20)
        if not ok or not out or "apiVersion" not in out:
            return None
        body = out.split("===FILE:", 1)[-1].split("\n", 1)[-1].strip()
        clusters = []
        try:
            import yaml
            doc = yaml.safe_load(body) or {}
            for c in doc.get("clusters") or []:
                cn = (c.get("name") or "").strip()
                srv = (((c.get("cluster") or {}).get("server")) or "").strip()
                if cn or srv:
                    clusters.append({"name": cn, "server": srv})
        except Exception:
            for m in re.finditer(r"server:\s*(\S+)", body):
                clusters.append({"name": "", "server": m.group(1)})
        return {"host": ip, "path": "远程目标机", "clusters": clusters}

    with ThreadPoolExecutor(max_workers=min(16, len(ips))) as ex:
        for r in ex.map(_probe, ips):
            if r:
                results.append(r)
    return jsonify({"results": results})


@app.route("/api/discover/import", methods=["POST"])
def api_discover_import():
    """将勾选的探测结果导入对应配置；未导入的资源不会参与巡检。"""
    data = request.get_json(silent=True) or {}
    kind = (data.get("kind") or "").strip()
    items = data.get("items") or []
    if kind == "hosts":
        current = _read_hosts_config()
        seen = {x["ip"] for x in current}
        n = 0
        for it in items:
            ip = (it.get("ip") or "").strip()
            if ip and ip not in seen:
                seen.add(ip)
                n += 1
                current.append({
                    "ip": ip,
                    "port": str(it.get("port") or 22),
                    "username": (it.get("username") or "").strip(),
                    "password": (it.get("password") or "").strip(),
                    "name": (it.get("name") or it.get("hostname") or "").strip(),
                })
        _write_hosts_config(current)
        return jsonify({"ok": True, "imported": n})
    if kind == "middleware":
        current = _read_middleware_config()
        seen = {(x["ip"], str(x["port"])) for x in current}
        n = 0
        for it in items:
            ip, port = (it.get("ip") or "").strip(), str(it.get("port") or "").strip()
            if ip and port and (ip, port) not in seen:
                seen.add((ip, port))
                n += 1
                current.append({"ip": ip, "port": port, "name": (it.get("name") or it.get("service") or "").strip()})
        _write_middleware_config(current)
        return jsonify({"ok": True, "imported": n})
    if kind == "databases":
        current = _read_databases_config()
        seen = {(x["host"], str(x["port"])) for x in current}
        db_guess = {3306: "mysql", 5432: "postgresql", 6379: "redis", 27017: "mysql"}
        n = 0
        for it in items:
            host, port = (it.get("ip") or it.get("host") or "").strip(), str(it.get("port") or "").strip()
            if host and port and (host, port) not in seen:
                seen.add((host, port))
                n += 1
                dtype = (it.get("type") or "").strip() or db_guess.get(int(port) if port.isdigit() else 0, "mysql")
                current.append({"host": host, "port": port, "username": (it.get("username") or "").strip(),
                                "password": (it.get("password") or "").strip(), "type": dtype})
        _write_databases_config(current)
        return jsonify({"ok": True, "imported": n, "hint": "密码留空，请在「配置管理-数据库」中补填"})
    if kind == "components":
        current = _read_components_config()
        seen = {(x["type"], x["host"], str(x["port"])) for x in current}
        comp_guess = {3306: "mysql", 5432: "postgresql", 6379: "redis", 9200: "elasticsearch",
                      8848: "nacos", 18083: "emqx", 9042: "cassandra", 80: "nginx", 443: "nginx"}
        n = 0
        for it in items:
            host, port = (it.get("ip") or it.get("host") or "").strip(), str(it.get("port") or "").strip()
            ctype = (it.get("type") or "").strip().lower()
            if not ctype and port.isdigit():
                ctype = comp_guess.get(int(port), "")
            if not ctype or ctype not in cc.COMPONENT_TYPES:
                continue
            key = (ctype, host, port)
            if host and key not in seen:
                seen.add(key)
                n += 1
                svc = (it.get("service") or "").strip()
                current.append({
                    "id": uuid.uuid4().hex[:12],
                    "name": (it.get("name") or (f"{svc or ctype}-{host}" if host else ctype)).strip(),
                    "type": ctype, "host": host, "port": port,
                    "username": "", "password": "", "enabled": True,
                    "extra": {}, "manual_items": [],
                })
        _write_components_config(current)
        return jsonify({"ok": True, "imported": n, "hint": "账号密码留空，请在「配置管理-组件」中补填"})
    if kind == "k8s":
        path = (data.get("path") or "").strip()
        name = (data.get("name") or "").strip()
        remote_host = (data.get("host") or "").strip()
        if remote_host:
            try:
                rport = int(data.get("port") or 22)
            except (TypeError, ValueError):
                rport = 22
            ok, out, err = _ssh_exec(
                remote_host, rport, data.get("username"), data.get("password"),
                f'if [ -f "{path}" ]; then cat "{path}" 2>/dev/null; else exit 9; fi', timeout=25)
            if not ok or not out or "apiVersion" not in out:
                return jsonify({"ok": False, "error": f"远程读取 kubeconfig 失败: {err or '无内容'}"}), 400
            content = _resolve_k8s_servers(remote_host, rport, data.get("username"), data.get("password"), out.strip())
        else:
            if not path or not os.path.isfile(path):
                return jsonify({"ok": False, "error": "kubeconfig 文件不存在"}), 400
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        cfg = load_config()
        k8s = cfg.setdefault("k8s", {})
        kcs = k8s.get("kubeconfigs")
        if not isinstance(kcs, list):
            kcs = []
        existing_names = {(x.get("name") or "").strip() for x in kcs if isinstance(x, dict)}
        cname = name or os.path.splitext(os.path.basename(path))[0] or "cluster"
        if cname in existing_names:
            return jsonify({"ok": True, "imported": 0, "hint": f"集群 {cname} 已存在"})
        kcs.append({"name": cname, "content": content.strip(), "inspect_ns_mode": "all", "namespaces": []})
        k8s["kubeconfigs"] = _sanitize_k8s_kubeconfigs(kcs)
        _save_config(cfg)
        return jsonify({"ok": True, "imported": 1})
    return jsonify({"ok": False, "error": f"未知导入类型 {kind}"}), 400


# 进程特征 → 服务类型（仅用于「进程识别」，特征要求具体，避免长 classpath 误判）
PROCESS_SERVICE_PATTERNS = [
    (r'redis-server|redis-sentinel|valkey-server', 'Redis'),
    (r'nacos-server|nacos\.standalone|nacos\.home|nacos\.naming|nacos\.core|nacos-config', 'Nacos'),
    (r'xxl-job-admin|xxl-job-core|xxl_job', 'XXL-JOB'),
    (r'org\.apache\.flink|flink-(kubernetes|standalone|dist|clustr)|flink-clusters', 'Flink'),
    (r'\bemqx\b|emqx-broker|\bekka\b', 'EMQX'),
    (r'kuboard', 'Kuboard'),
    (r'org\.apache\.kafka\.server|kafka\.Kafka|kafka-server\.jar|kafka_2\.1[0-9]-', 'Kafka'),
    (r'org\.apache\.rocketmq\.(namesrv|broker)|RocketMQStartup|rocketmq-(namesrv|broker)', 'RocketMQ'),
    (r'org\.elasticsearch\.bootstrap\.Elasticsearch|elasticsearch-[0-9]|/elasticsearch/bin/', 'Elasticsearch'),
    (r'org\.apache\.cassandra\.service\.CassandraDaemon|CassandraDaemon', 'Cassandra'),
    (r'\bpostgres(\s|$)|postmaster|bin/postgres\b', 'PostgreSQL'),
    (r'\bmysqld\b|mysql_safe', 'MySQL'),
]


def _detect_process_service(cmd):
    """按进程命令行识别服务类型（要求特征具体，避免误判）。"""
    c = (cmd or "").strip()
    if not c:
        return ""
    for pat, label in PROCESS_SERVICE_PATTERNS:
        if re.search(pat, c, re.I):
            return label
    return ""


_K8S_IMAGE_SERVICES = (
    ("xxl-job", "XXL-JOB"),
    ("nacos-server", "Nacos"),
    ("rocketmq-broker", "RocketMQ"),
    ("rocketmq-namesrv", "RocketMQ"),
    ("rocketmq:", "RocketMQ"),
    ("kafka-", "Kafka"),
    ("kafka:", "Kafka"),
    ("emqx", "EMQX"),
    ("flink", "Flink"),
    ("kuboard", "Kuboard"),
    ("redis", "Redis"),
)
_K8S_IMAGE_SKIP = ("exporter", "promtail", "operator", "reload", "kuboard-agent", "kafka-ui", "dashboard")


def _detect_k8s_middlewares():
    """从 K8s 工作负载镜像识别中间件（主机进程探测覆盖不到的部署方式）。"""
    out = []
    try:
        from kubernetes import client as k8s_client
        from kubernetes.config import load_kube_config
    except Exception:
        return out
    for kc in _read_k8s_config().get("kubeconfigs") or []:
        content = kc.get("content") or ""
        if not content:
            continue
        path = None
        pods = None
        try:
            fd, path = tempfile.mkstemp(suffix=".kubeconfig", prefix="ioc_k8s_")
            os.write(fd, content.encode("utf-8"))
            os.close(fd)
            load_kube_config(config_file=path)
            v1 = k8s_client.CoreV1Api()
            pods = v1.list_pod_for_all_namespaces()
        except Exception:
            pods = None
        finally:
            if path:
                try:
                    os.unlink(path)
                except Exception:
                    pass
        if not pods:
            continue
        for p in (getattr(pods, "items", None) or []):
            host = ""
            try:
                host = (getattr(p.status, "host_ip", "") or "") or (getattr(p.status, "pod_ip", "") or "")
            except Exception:
                host = ""
            if not host:
                continue
            for c in (getattr(p.spec, "containers", None) or []):
                img = (getattr(c, "image", "") or "").lower()
                if not img or any(x in img for x in _K8S_IMAGE_SKIP):
                    continue
                for key, label in _K8S_IMAGE_SERVICES:
                    if key in img:
                        port = SERVICE_DEFAULT_PORTS.get(label.lower())
                        if not port:
                            break
                        out.append({"ip": host, "port": str(port), "name": label, "via": "k8s"})
                        break
    seen = set()
    uniq = []
    for it in out:
        key = (it["ip"], it["port"], it["name"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)
    return uniq


def _build_probe_cmd():
    """SSH 探测命令：主机名/系统 + 监听端口(含进程命令行) + docker 容器 + 服务进程特征。"""
    return (
        "hostname; (head -1 /etc/os-release 2>/dev/null) || uname -r; "
        "{ ss -tlnpH 2>/dev/null || netstat -tlnp 2>/dev/null; } | "
        "while IFS= read -r line; do "
        "addr=$(echo \"$line\" | awk '{print $4}'); "
        "pid=$(echo \"$line\" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2); "
        "cmd=''; "
        "if [ -n \"$pid\" ]; then cmd=$(tr '\\0' ' ' < /proc/$pid/cmdline 2>/dev/null | cut -c1-200); fi; "
        "echo \"$addr|$pid|$cmd\"; done; "
        "echo '===DOCKER==='; "
        "docker ps --format '{{.Names}}|{{.Image}}|{{.Ports}}' 2>/dev/null; "
        "echo '===PROCS==='; "
        "ps -eo comm=,args= 2>/dev/null | grep -iE 'nacos|xxl-job|flink|redis-server|emqx|kuboard|kafka|zookeeper|rocketmq|cassandra|elasticsearch' | grep -v grep | head -12"
    )


@app.route("/api/discover/auto", methods=["POST"])
def api_discover_auto():
    """一键自动探测并导入：
    1) SSH 逐台登录目标机，取主机名/系统 + ss -tln 真实监听端口
    2) 主机 → hosts.txt；数据库端口 → databases.txt（密码留空待补填）；
       组件端口 → components；其余端口 → middleware.txt（K8S 基础端口跳过）
    3) 到 master 特征主机上找 kubeconfig → 导入 K8S 集群
    """
    data = request.get_json(silent=True) or {}
    ips = _parse_targets(data.get("targets"))
    if not ips:
        return jsonify({"ok": False, "error": "请填写探测范围"}), 400
    try:
        ssh_port = int(data.get("ssh_port") or data.get("port") or 22)
    except (TypeError, ValueError):
        ssh_port = 22
    username = (data.get("username") or "root").strip()
    password = data.get("password") or ""
    if not HAS_PARAMIKO:
        return jsonify({"ok": False, "error": "未安装 paramiko"}), 503

    def _probe(ip):
        base = {"ip": ip, "ok": False, "hostname": "", "os": "", "ports": [], "services": {}, "error": ""}
        # 一次 SSH 取回：主机名、系统、每个监听端口的 pid 与进程命令行（root 可读 /proc）
        probe_cmd = _build_probe_cmd()
        ok, out, err = _ssh_exec(ip, ssh_port, username, password, probe_cmd, timeout=45)
        if not ok or not out:
            base["error"] = err or "SSH 登录失败"
            return base
        lines = [x.strip() for x in out.splitlines() if x.strip()]
        base["ok"] = True
        if lines:
            base["hostname"] = lines[0]
        if len(lines) > 1:
            base["os"] = lines[1]
        # 区分「监听端口段」「docker ps 段」「进程特征段」
        sock_lines = lines[2:]
        docker_lines = []
        proc_lines = []
        di = next((i for i, ln in enumerate(sock_lines) if ln.startswith("===DOCKER===")), -1)
        if di >= 0:
            docker_lines = sock_lines[di + 1:]
            sock_lines = sock_lines[:di]
        pi = next((i for i, ln in enumerate(docker_lines) if ln.startswith("===PROCS===")), -1)
        if pi >= 0:
            proc_lines = docker_lines[pi + 1:]
            docker_lines = docker_lines[:pi]
        docker_map = _parse_docker_ps_map(docker_lines)
        ports = set()
        for ln in sock_lines:
            if "|" not in ln:
                continue
            seg = ln.split("|", 2)
            addr_port = seg[0].strip()
            cmd = seg[2].strip() if len(seg) > 2 else ""
            if ":" not in addr_port:
                continue
            addr, _, port_s = addr_port.rpartition(":")
            if not port_s.isdigit():
                continue
            a = addr.strip("[]").lower()
            # 仅回环监听的服务外部不可达，不导入（避免探测正常、巡检全异常）
            if a.startswith("127.") or a in ("::1", "localhost"):
                continue
            port = int(port_s)
            ports.add(port)
            name = _service_name_from_cmd(cmd, port, docker_map)
            if name:
                base["services"][port] = name
        base["ports"] = sorted(ports)
        # 进程特征识别：补上「只监听 Pod IP 或未对外暴露端口」的服务（如 Flink TaskManager）
        proc_ports = set()
        for pl in proc_lines:
            pl = pl.strip()
            if not pl or cc._is_monitoring_name(pl):
                continue
            pname = _detect_process_service(pl)
            stype = _detected_service_type(pname)
            dport = SERVICE_DEFAULT_PORTS.get(stype) if stype else None
            if not dport or dport in base["services"]:
                continue
            base["services"][dport] = pname
            ports.add(dport)
            proc_ports.add(dport)
        # 端口集合需在进程识别之后再汇总，否则进程识别出的服务不会进入导入清单
        base["ports"] = sorted(ports)
        base["process_ports"] = sorted(proc_ports)
        # 计划任务里的数据库备份：探测今天/昨天是否备份成功
        try:
            base["backup"] = _probe_host_backup_tasks(ip, ssh_port, username, password)
        except Exception as e:
            base["backup"] = {"tasks": [], "checked_at": _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
                              "error": str(e)}
        return base

    hosts_ok = []
    port_map = {}
    services_map = {}
    proc_port_map = {}
    backup_map = {}
    with ThreadPoolExecutor(max_workers=min(32, len(ips))) as ex:
        for r in ex.map(_probe, ips):
            if r.get("ok"):
                hosts_ok.append(r)
                port_map[r["ip"]] = r.get("ports") or []
                services_map[r["ip"]] = r.get("services") or {}
                proc_port_map[r["ip"]] = set(r.get("process_ports") or [])
                backup_map[r["ip"]] = r.get("backup") or {"tasks": []}
            else:
                log.info("自动探测主机 %s 失败: %s", r.get("ip"), r.get("error"))

    # 备份任务探测结果落盘，供数据库深度巡检的「备份是否成功」使用
    if backup_map:
        bk_all = _load_backup_status()
        bk_all.update(backup_map)
        _save_backup_status(bk_all)

    imported = {"hosts": 0, "middleware": 0, "databases": 0, "components": 0, "k8s": 0}
    details = {"hosts": [], "middleware": [], "databases": [], "components": [], "k8s": [], "failed": []}

    # 1. 主机
    current_hosts = _read_hosts_config()
    seen_ips = {x["ip"] for x in current_hosts}
    for h in hosts_ok:
        if h["ip"] not in seen_ips:
            seen_ips.add(h["ip"])
            imported["hosts"] += 1
            entry = {"ip": h["ip"], "port": str(ssh_port), "username": username,
                     "password": password, "name": h.get("hostname") or ""}
            current_hosts.append(entry)
            details["hosts"].append({"ip": h["ip"], "name": h.get("hostname") or "",
                                     "backup": h.get("backup") or {"tasks": []}})
    _write_hosts_config(current_hosts)

    # 2. 按监听端口分类
    skip_ports = K8S_INFRA_PORTS | {22, ssh_port, 111, 179}
    mw = _read_middleware_config()
    # 清理历史遗留的无名条目（'TCP 12345' 这类占位名不再保留）
    mw = [x for x in mw if not _is_generic_mw_name(x.get("name"))]
    mw_seen = {(x["ip"], str(x["port"])) for x in mw}
    dbs = _read_databases_config()
    db_seen = {(x["host"], str(x["port"])) for x in dbs}
    comps = _read_components_config()
    comp_seen = {(x["type"], x["host"], str(x["port"])) for x in comps}
    for ip, ports in port_map.items():
        for p in ports:
            if p in skip_ports or p in TRANSPORT_ONLY_PORTS:
                continue
            # 探测到的真实服务名（识别不出名字的直接跳过，不写入）
            mw_name = ((services_map or {}).get(ip) or {}).get(p, "").strip()
            stype = _detected_service_type(mw_name, p)
            if not mw_name and not stype:
                continue
            # 数据监控类组件（node-exporter / prometheus 等）不是业务中间件，不纳入巡检
            if cc._is_monitoring_name(mw_name):
                continue
            # K8S 体系组件由 K8S 巡检覆盖，不计入中间件
            if any(k.lower() in mw_name.lower() for k in K8S_INFRA_NAME_KEYS):
                continue
            # 脚本类进程（app.py 之类）不是可识别的业务服务，不导入
            if re.search(r"[\w\-]+\.(py|js|sh|pl|rb)$", mw_name or "", re.I):
                continue
            # Cassandra 内部端口(7000/9160)不单独导入，只保留 CQL 主端口 9042
            if stype == "cassandra" and p != 9042:
                continue
            # 数据库类：MySQL / PostgreSQL / Cassandra 统一进「数据库」类别
            if stype in ("mysql", "postgresql", "cassandra"):
                key = (ip, str(p))
                if key not in db_seen:
                    db_seen.add(key)
                    imported["databases"] += 1
                    e = {"host": ip, "port": str(p), "username": "", "password": "", "type": stype}
                    dbs.append(e)
                    details["databases"].append({"host": ip, "port": p, "type": stype})
                # 数据库类统一进「数据库」类别（深度检查随数据库巡检一并执行），不再重复建组件
                continue
            # 其余识别出的服务（Redis / Nacos / Elasticsearch / RocketMQ / Flink / XXL-JOB /
            # Kuboard / EMQX / Kafka / Nginx …）→ 中间件清单；深度巡检由中间件清单自动派生组件
            if not mw_name:
                continue
            e = {"ip": ip, "port": str(p), "name": mw_name}
            if str(p) in (proc_port_map.get(ip) or set()):
                e["via"] = "process"
            if (ip, str(p)) in mw_seen:
                # 已存在则刷新名称与来源标记（进程/K8s 识别来源需要持久化）
                for x in mw:
                    if x["ip"] == ip and str(x["port"]) == str(p):
                        x["name"] = mw_name or x.get("name")
                        if e.get("via"):
                            x["via"] = e["via"]
                        break
                continue
            mw_seen.add((ip, str(p)))
            imported["middleware"] += 1
            mw.append(e)
            details["middleware"].append(e)
    # K8s 工作负载中的中间件（主机进程探测不到的部署方式，如 XXL-JOB/Nacos/Flink 等）
    for it in _detect_k8s_middlewares():
        key = (str(it["ip"]), str(it["port"]))
        hit = None
        for x in mw:
            if str(x.get("ip")) == str(it["ip"]) and str(x.get("port")) == str(it["port"]):
                hit = x
                break
        if hit is not None:
            hit["name"] = it.get("name") or hit.get("name")
            hit["via"] = it.get("via") or hit.get("via")
            continue
        mw_seen.add(key)
        imported["middleware"] += 1
        mw.append(it)
        details["middleware"].append(it)
    _write_middleware_config(mw)
    _write_databases_config(dbs)
    _write_components_config(comps)

    # 3. K8S：优先 master 特征主机
    k8s_content = ""
    k8s_path = ""
    k8s_from = ""
    def _is_master(h):
        return ("master" in (h.get("hostname") or "").lower()) or (6443 in (h.get("ports") or []))
    ordered = sorted(hosts_ok, key=lambda h: 0 if _is_master(h) else 1)
    for h in ordered[:3]:
        ok, out, _ = _ssh_exec(h["ip"], ssh_port, username, password, KUBECONFIG_REMOTE_CMD, timeout=25)
        if ok and out and "apiVersion" in out:
            k8s_content = out
            k8s_from = h["ip"]
            m = re.match(r"===FILE:(.+)", out.split("===FILE:", 1)[1].splitlines()[0])
            k8s_path = m.group(1).strip() if m else ""
            break

    if k8s_content:
        body = k8s_content.split("===FILE:", 1)[1].split("\n", 1)[-1].strip()
        # 域名 server → 源主机解析出的 IP；TLS 校验失败自动降级为跳过校验
        body = _resolve_k8s_servers(k8s_from, ssh_port, username, password, body)
        works, err = _k8s_works(body)
        if not works and _tls_error(err):
            body2 = _k8s_force_skip_verify(body)
            works2, _ = _k8s_works(body2)
            if works2:
                body = body2
                works = True
        if not works:
            log.warning("自动探测: kubeconfig 连接验证失败（仍导入，可稍后手动调整）: %s", err)
        cluster_name = _parse_kubeconfig_name(body) or next(
            (h.get("hostname") for h in hosts_ok if h["ip"] == k8s_from), "") or "k8s-cluster"
        cfg = load_config()
        k8s = cfg.setdefault("k8s", {})
        kcs = k8s.get("kubeconfigs") if isinstance(k8s.get("kubeconfigs"), list) else []
        existing_servers = set()
        existing_names = set()
        for kc in kcs:
            if not isinstance(kc, dict):
                continue
            existing_names.add((kc.get("name") or "").strip())
            for m in re.finditer(r"server:\s*(\S+)", kc.get("content") or ""):
                existing_servers.add(m.group(1))
        new_servers = [m.group(1) for m in re.finditer(r"server:\s*(\S+)", body) if m.group(1) not in existing_servers]
        if cluster_name not in existing_names and (new_servers or not kcs):
            kcs.append({"name": cluster_name, "content": body, "inspect_ns_mode": "all", "namespaces": []})
            k8s["kubeconfigs"] = _sanitize_k8s_kubeconfigs(kcs)
            _save_config(cfg)
            imported["k8s"] = 1
            details["k8s"].append({"name": cluster_name, "from": f"{k8s_from}{k8s_path}"})
    for ip in [x["ip"] for x in _parse_targets(data.get("targets")) if x not in port_map]:
        details["failed"].append({"ip": ip, "error": "SSH 不可达或登录失败"})

    log.info("自动探测完成 hosts=%s mw=%s db=%s comp=%s k8s=%s",
             imported["hosts"], imported["middleware"], imported["databases"],
             imported["components"], imported["k8s"])
    return jsonify({"ok": True, "imported": imported, "details": details})

# ---------- 页面 ----------
@app.route("/")
def index():
    config = load_config()
    dashboard_title = (config.get("dashboard_title") or "运维巡检仪表盘").strip()
    return render_template("dashboard.html", dashboard_title=dashboard_title)

# ---------- API ----------
def get_summary_data():
    """汇总各维度正常/异常数量（供 API 与报告推送共用）。"""
    h = collect_hosts()
    m = collect_middleware()
    k = collect_k8s()
    d = collect_databases()
    comp = collect_components()
    k8s_cl = collect_k8s_cluster_health()

    def summarize(items, normal_values):
        total = len(items)
        normal = sum(1 for i in items if i.get("status") in normal_values)
        return {"total": total, "normal": normal, "abnormal": total - normal}

    def summarize_db(items):
        # 数据库：仅宕机算「异常」，深度检查问题算「警告」
        total = len(items)
        abnormal = sum(1 for i in items if i.get("status") == "异常")
        warning = sum(1 for i in items if i.get("status") == "警告")
        normal = total - abnormal - warning
        return {"total": total, "normal": normal, "warning": warning, "abnormal": abnormal}

    def summarize_k8s(items):
        total = len(items)
        normal = sum(
            1 for i in items
            if i.get("status") == "Running" and not i.get("restarted_today", False)
        )
        return {"total": total, "normal": normal, "abnormal": total - normal}

    cfg_snap = load_config()
    cl_abnormal = sum(1 for c in k8s_cl if c.get("status") != "正常")
    # 安全类巡检汇总（来自最近一次安全巡检结果）
    sec = _LAST_INSPECTION.get("security") or {}
    sec_stats = (sec.get("summary") or {}).get("stats") or {}
    sec_summary = {
        "total": (sec.get("summary") or {}).get("total", 0),
        "normal": sec_stats.get("正常", 0),
        "abnormal": sec_stats.get("异常", 0),
        "warning": sec_stats.get("警告", 0),
        "manual": sec_stats.get("手动", 0),
        "assets": (sec.get("summary") or {}).get("assets", 0),
    }
    return {
        "host": summarize(h, ["正常"]),
        "middleware": summarize(m, ["正常"]),
        "k8s": summarize_k8s(k),
        "database": summarize_db(d),
        "component": summarize(comp, ["正常"]),
        "k8s_cluster": {"total": len(k8s_cl), "normal": len(k8s_cl) - cl_abnormal, "abnormal": cl_abnormal},
        "k8s_cert_expiry": _k8s_summary_cert_expiry(cfg_snap),
        "security": sec_summary,
    }


def _collect_lists_for_dedup():
    return {
        "host": collect_hosts(),
        "middleware": collect_middleware(),
        "k8s": collect_k8s(),
        "database": collect_databases(),
        "component": collect_components(),
    }


def build_report_export_bytes(fmt="html", lang="zh"):
    """生成报告二进制（供推送 receiver，不经过 HTTP）。"""
    fmt = (fmt or "html").strip().lower()
    if fmt not in ("html", "xlsx"):
        fmt = "html"
    if (lang or "zh").strip().lower() != "en":
        lang = "zh"
    else:
        lang = "en"
    labels = EXPORT_LABELS.get(lang, EXPORT_LABELS["zh"])
    ts = _dt.now().strftime("%Y%m%d_%H%M%S")
    report = build_export_report()
    if fmt == "html":
        # 5002 接收端报告必须与基线程序输出一致，使用基线模板；
        # 5003 报告中心才使用最新的 report_export.html（含分区与分页）。
        html = render_template("report_export_baseline.html", report=report, labels=labels, lang=lang)
        filename = f"inspection_report_{ts}.html"
        return html.encode("utf-8"), filename, fmt, "text/html; charset=utf-8"
    try:
        from openpyxl import Workbook
        from io import BytesIO
    except ImportError:
        raise RuntimeError("未安装 openpyxl，无法导出 xlsx")
    wb = Workbook()
    ws0 = wb.active
    ws0.title = labels["overview"]
    ws0.append([labels["report_title"], ""])
    ws0.append([labels["generated_at"], report["generated_at"]])
    ws0.append([])
    s = report["summary"]
    ws0.append([labels["type"], labels["total"], labels["normal"], labels["abnormal"]])
    for key, key_label in [("host", "host"), ("middleware", "middleware"), ("k8s", "k8s"), ("database", "database")]:
        ws0.append([labels[key_label], s[key]["total"], s[key]["normal"], s[key]["abnormal"]])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"inspection_report_{ts}.xlsx"
    return buf.getvalue(), filename, fmt, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@app.route("/api/summary")
def summary():
    data = get_summary_data()
    _cache_last("summary", data)
    return jsonify(data)


def build_export_report():
    """执行全量巡检并汇总，异常项附带详情（主机告警、Pod 容器/事件、数据库告警、组件巡检项）。"""
    from datetime import datetime
    cfg_snap = load_config()
    h = collect_hosts()
    m = collect_middleware()
    k = collect_k8s()
    d = collect_databases()
    comp = collect_components()
    k8s_cl = collect_k8s_cluster_health()

    def summarize(items, normal_values):
        total = len(items)
        normal = sum(1 for i in items if i.get("status") in normal_values)
        return {"total": total, "normal": normal, "abnormal": total - normal}

    def summarize_db(items):
        # 数据库：仅宕机算「异常」，深度检查问题算「警告」
        total = len(items)
        abnormal = sum(1 for i in items if i.get("status") == "异常")
        warning = sum(1 for i in items if i.get("status") == "警告")
        normal = total - abnormal - warning
        return {"total": total, "normal": normal, "warning": warning, "abnormal": abnormal}

    def summarize_k8s(items):
        total = len(items)
        normal = sum(1 for i in items if i.get("status") == "Running" and not i.get("restarted_today", False))
        return {"total": total, "normal": normal, "abnormal": total - normal}

    for item in h:
        if item.get("status") != "正常":
            item["abnormal_detail"] = get_host_detail_data(item.get("ip", ""))

    for item in k:
        if item.get("status") != "Running" or item.get("restarted_today", False):
            item["abnormal_detail"] = get_pod_detail_data(
                item.get("cluster", ""), item.get("namespace", ""), item.get("name", "")
            )

    for item in d:
        if item.get("status") != "正常":
            item["abnormal_detail"] = get_database_detail_data(item.get("host", ""), item.get("port", ""))
        item["deep_items"] = item.get("deep_items") or []

    for item in comp:
        if item.get("status") != "正常":
            item["abnormal_detail"] = {
                "error": item.get("error"),
                "items": item.get("items") or [],
            }

    # 导出时每类优先将异常排在前面
    def _abnormal_first_host(item):
        return 0 if item.get("status") != "正常" else 1
    def _abnormal_first_mw(item):
        return 0 if item.get("status") != "正常" else 1
    def _abnormal_first_k8s(item):
        if item.get("status") != "Running":
            return 0
        if item.get("restarted_today", False):
            return 0
        return 1
    def _abnormal_first_db(item):
        return 0 if item.get("status") != "正常" else 1
    h = sorted(h, key=_abnormal_first_host)
    m = sorted(m, key=_abnormal_first_mw)
    k = sorted(k, key=_abnormal_first_k8s)
    d = sorted(d, key=_abnormal_first_db)

    # 安全类巡检：分组与明细均按「异常 → 警告 → 正常 → 手动」排序，异常置顶
    sec = _LAST_INSPECTION.get("security") or {}
    sec_groups = []
    if sec.get("groups"):
        _so = {"异常": 0, "警告": 1, "正常": 2, "手动": 3}
        for g in sec["groups"]:
            items = sorted(g.get("items") or [],
                           key=lambda it: (_so.get(it.get("status"), 9),
                                          str(it.get("asset_label") or it.get("target") or ""),
                                          it.get("no") or 0))
            g2 = dict(g)
            g2["items"] = items
            sec_groups.append(g2)
        sec_groups.sort(key=lambda g: (0 if g.get("abnormal") else (1 if g.get("warn") else 2),
                                      str(g.get("group") or "")))
    sec = dict(sec)
    sec["groups"] = sec_groups
    sec_stats = (sec.get("summary") or {}).get("stats") or {}
    sec_summary = {
        "total": (sec.get("summary") or {}).get("total", 0),
        "normal": sec_stats.get("正常", 0),
        "abnormal": sec_stats.get("异常", 0),
        "warning": sec_stats.get("警告", 0),
        "manual": sec_stats.get("手动", 0),
        "assets": (sec.get("summary") or {}).get("assets", 0),
    }

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "host": summarize(h, ["正常"]),
            "middleware": summarize(m, ["正常"]),
            "k8s": summarize_k8s(k),
            "database": summarize_db(d),
            "component": summarize(comp, ["正常"]),
            "k8s_cert_expiry": _k8s_summary_cert_expiry(cfg_snap),
            "security": sec_summary,
        },
        "hosts": h,
        "middleware": m,
        "k8s": k,
        "databases": d,
        "components": comp,
        "k8s_cluster": k8s_cl,
        "security": sec,
    }


@app.route("/api/hosts")
def api_hosts():
    data = collect_hosts()
    _cache_last("hosts", data)
    return jsonify(data)

@app.route("/api/middleware")
def api_middleware():
    data = collect_middleware()
    _cache_last("middleware", data)
    return jsonify(data)

@app.route("/api/k8s")
def api_k8s():
    data = collect_k8s()
    _cache_last("k8s", data)
    return jsonify(data)


@app.route("/api/k8s/namespaces", methods=["GET"])
def api_k8s_namespaces_list():
    """从已配置的集群拉取命名空间列表；按集群分组(by_cluster)，并给出合并列表(namespaces)。
    查询参数 cluster=名称 时仅返回该集群的列表（用于单集群弹窗）。"""
    if not HAS_K8S:
        return jsonify({"namespaces": [], "by_cluster": {}, "errors": {}, "error": "未安装 kubernetes 模块"})
    cfg = load_config()
    kubeconfigs = cfg.get("k8s", {}).get("kubeconfigs") or []
    if not isinstance(kubeconfigs, list) or not kubeconfigs:
        return jsonify({"namespaces": [], "by_cluster": {}, "errors": {}, "error": "请先添加集群"})
    cluster_q = (request.args.get("cluster") or "").strip()
    names = set()
    by_cluster = {}
    errors = {}
    for item in kubeconfigs:
        cluster_name = (item.get("name") or "").strip()
        content = (item.get("content") or "").strip()
        if not cluster_name or not content:
            continue
        if cluster_q and cluster_name != cluster_q:
            continue
        path = None
        try:
            fd, path = tempfile.mkstemp(suffix=".kubeconfig", prefix="ioc_")
            os.write(fd, content.encode("utf-8"))
            os.close(fd)
            load_kube_config(config_file=path)
            v1 = k8s_client.CoreV1Api()
            ret = v1.list_namespace()
            cluster_ns = []
            for ns in ret.items or []:
                meta = getattr(ns, "metadata", None)
                n = getattr(meta, "name", None) if meta else None
                if n:
                    names.add(n)
                    cluster_ns.append(n)
            by_cluster[cluster_name] = sorted(cluster_ns)
        except Exception as e:
            err_msg = str(e)
            print(f"list_namespace for cluster {cluster_name!r}: {e}")
            errors[cluster_name] = err_msg
        finally:
            if path and os.path.exists(path):
                try:
                    os.unlink(path)
                except Exception:
                    pass
    if cluster_q and not by_cluster and not errors:
        return jsonify({"namespaces": [], "by_cluster": {}, "errors": {}, "error": "未找到该集群"})
    return jsonify({"namespaces": sorted(names), "by_cluster": by_cluster, "errors": errors})


def _get_kubeconfig_content_by_cluster(cluster_name):
    """根据集群名称返回对应的 kubeconfig 内容，未找到返回 None"""
    cfg = load_config()
    kubeconfigs = cfg.get("k8s", {}).get("kubeconfigs") or []
    for item in kubeconfigs:
        if (item.get("name") or "").strip() == (cluster_name or "").strip():
            return (item.get("content") or "").strip()
    return None


def _k8s_safe_str(val):
    """将可能为 datetime/V1Time 等类型转为可 JSON 序列化的字符串"""
    if val is None:
        return ""
    if hasattr(val, "isoformat"):
        return getattr(val, "isoformat", lambda: str(val))()
    return str(val)


def _k8s_restarted_today(pod):
    """近 N 天内有重启则视为「因重启导致的异常」，N 从 config.json 的 k8s.restart_abnormal_days 读取（默认 3）"""
    if (pod.get("restart_count") or 0) < 1:
        return False
    raw = pod.get("last_restart_at")
    if not raw:
        return False
    try:
        cfg = load_config()
        days = _k8s_restart_abnormal_days_from_config(cfg)
        if hasattr(raw, "date"):
            restart_date = raw.date()
        else:
            s = str(raw).strip()
            if not s:
                return False
            if "T" in s:
                s = s.split("T")[0]
            restart_date = _dt.strptime(s[:10], "%Y-%m-%d").date()
        now_date = _dt.now().date()
        delta_days = (now_date - restart_date).days
        return delta_days < days
    except Exception:
        return False


def get_pod_detail_data(cluster, namespace, name):
    """获取 Pod 详情数据（供 API 与导出共用），失败返回 None"""
    if not HAS_K8S:
        return None
    content = _get_kubeconfig_content_by_cluster(cluster)
    if not content:
        return None
    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".kubeconfig", prefix="ioc_")
        os.write(fd, content.encode("utf-8"))
        os.close(fd)
        fd = None
        load_kube_config(config_file=path)
        v1 = k8s_client.CoreV1Api()
        pod = v1.read_namespaced_pod(name=name, namespace=namespace)
        status = getattr(pod, "status", None)
        meta = getattr(pod, "metadata", None) or {}
        phase = ""
        if status:
            phase = getattr(status, "phase", None) or ""
        phase = str(phase) if phase is not None else ""

        # 容器状态（含「X天内重启过」/「N天前重启」标注）
        cfg = load_config()
        restart_abnormal_days = _k8s_restart_abnormal_days_from_config(cfg)
        detail_count_threshold = _k8s_restart_count_threshold_from_config(cfg)
        containers = []
        container_statuses = getattr(status, "container_statuses", None) or [] if status else []
        for cs in container_statuses:
            cname = str(getattr(cs, "name", "") or "")
            ready = bool(getattr(cs, "ready", False))
            restart_count = int(getattr(cs, "restart_count", 0) or 0)
            state_str = "Running"
            reason = ""
            message = ""
            state = getattr(cs, "state", None)
            if state:
                if getattr(state, "waiting", None):
                    state_str = "Waiting"
                    w = state.waiting
                    reason = str(getattr(w, "reason", "") or "")
                    message = str(getattr(w, "message", "") or "")
                elif getattr(state, "terminated", None):
                    state_str = "Terminated"
                    t = state.terminated
                    reason = str(getattr(t, "reason", "") or "")
                    message = str(getattr(t, "message", "") or "")
            last_reason = ""
            last_message = ""
            last_state = getattr(cs, "last_state", None)
            if last_state and getattr(last_state, "terminated", None):
                lt = last_state.terminated
                last_reason = str(getattr(lt, "reason", "") or "")
                last_message = str(getattr(lt, "message", "") or "")
            restart_days_ago = None
            restart_note = None
            started_at = None
            if state and getattr(state, "running", None):
                started_at = getattr(state.running, "started_at", None) or getattr(state.running, "startedAt", None)
            pod_key = "%s/%s/%s" % (cluster, namespace, name)
            restart_days_ago = None
            start_date = _k8s_started_at_to_date(started_at)
            if start_date is not None:
                restart_days_ago = (_dt.now().date() - start_date).days
            window_restarts = _k8s_restarts_in_window(pod_key, restart_count, started_at,
                                                      restart_abnormal_days)
            if window_restarts >= detail_count_threshold:
                restart_note = f"{restart_abnormal_days}天内重启{window_restarts}次，达到异常阈值{detail_count_threshold}次"
            elif window_restarts > 0:
                restart_note = f"{restart_abnormal_days}天内重启{window_restarts}次，未达阈值{detail_count_threshold}次"
            else:
                restart_note = f"{restart_abnormal_days}天内无重启记录"
            container_entry = {
                "name": cname,
                "ready": ready,
                "restart_count": window_restarts,
                "restart_count_total": restart_count,
                "state": state_str,
                "reason": reason,
                "message": message,
                "last_reason": last_reason,
                "last_message": last_message,
                "restart_days_ago": restart_days_ago,
                "restart_abnormal_days": restart_abnormal_days,
                "restart_count_threshold": detail_count_threshold,
                "restart_note": restart_note,
            }
            container_entry["abnormal_display"] = _k8s_container_abnormal_text(container_entry)
            containers.append(container_entry)

        # Pod 事件（Core V1 或 EventsV1，任一方失败不影响主流程）
        events = []
        try:
            ev_list = v1.list_namespaced_event(
                namespace=namespace,
                field_selector=f"involvedObject.name={name}",
            )
            for ev in (getattr(ev_list, "items", None) or []):
                events.append({
                    "type": str(getattr(ev, "type", "") or ""),
                    "reason": str(getattr(ev, "reason", "") or ""),
                    "message": str(getattr(ev, "message", "") or ""),
                    "count": int(getattr(ev, "count", 0) or 0),
                    "last_timestamp": _k8s_safe_str(getattr(ev, "last_timestamp", None)),
                })
        except Exception:
            try:
                ev_api = getattr(k8s_client, "EventsV1Api", None)
                if ev_api:
                    ev_v1 = ev_api()
                    ev_list_v1 = ev_v1.list_namespaced_event(
                        namespace=namespace,
                        field_selector=f"involvedObject.name={name}",
                    )
                    for ev in (getattr(ev_list_v1, "items", None) or []):
                        events.append({
                            "type": str(getattr(ev, "type", "") or ""),
                            "reason": str(getattr(ev, "reason", "") or ""),
                            "message": str(getattr(ev, "message", "") or ""),
                            "count": int(getattr(ev, "count", 0) or 0),
                            "last_timestamp": _k8s_safe_str(getattr(ev, "event_time", None) or getattr(ev, "last_timestamp", None)),
                        })
            except Exception:
                pass

        return {
            "cluster": cluster,
            "namespace": namespace,
            "name": name,
            "phase": phase,
            "creation_timestamp": _k8s_safe_str(getattr(meta, "creation_timestamp", None)),
            "containers": containers,
            "events": events,
        }
    except Exception as e:
        import traceback
        print(f"K8S pod detail error: {traceback.format_exc()}")
        return None
    finally:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass


@app.route("/api/k8s/pod/detail")
def api_k8s_pod_detail():
    """获取 Pod 详情：基本信息、容器状态与异常、事件列表"""
    if not HAS_K8S:
        return jsonify({"error": "K8S 模块未安装"}), 503
    cluster = request.args.get("cluster", "").strip()
    namespace = request.args.get("namespace", "").strip()
    name = request.args.get("name", "").strip()
    if not cluster or not namespace or not name:
        return jsonify({"error": "缺少 cluster / namespace / name 参数"}), 400
    content = _get_kubeconfig_content_by_cluster(cluster)
    if not content:
        return jsonify({"error": f"未找到集群 {cluster!r} 的 kubeconfig"}), 404
    data = get_pod_detail_data(cluster, namespace, name)
    if data is None:
        return jsonify({"error": "获取 Pod 详情失败"}), 500
    return jsonify(data)


@app.route("/api/databases")
def api_databases():
    data = collect_databases()
    _cache_last("databases", data)
    return jsonify(data)


@app.route("/api/databases/slowsql")
def api_databases_slowsql():
    """慢 SQL 列表（页面异步展示，不参与主巡检，保证巡检结果 10 秒内返回）。"""
    host = (request.args.get("host") or "").strip()
    port = (request.args.get("port") or "").strip()
    db_type = (request.args.get("type") or "").strip().lower()
    try:
        limit = int(request.args.get("limit") or 20)
    except (TypeError, ValueError):
        limit = 20
    if not host:
        return jsonify({"ok": False, "error": "缺少 host 参数"}), 400
    entry = None
    for db in _read_databases_config():
        if db["host"] == host and (not port or str(db["port"]) == port):
            entry = db
            break
    if not entry:
        return jsonify({"ok": False, "error": "未找到该数据库配置"}), 404
    payload = {
        "host": entry["host"], "port": entry["port"], "type": entry.get("type") or db_type,
        "username": entry.get("username") or "", "password": entry.get("password") or "",
        "extra": entry.get("extra") or {},
        "slow_query_seconds": (load_config().get("thresholds", {}).get("database") or {}).get("slow_query_time", 3),
    }
    res = cc.fetch_slow_queries(payload, limit=limit)
    res["host"] = entry["host"]
    res["port"] = entry["port"]
    res["type"] = payload["type"]
    return jsonify(res)


@app.route("/api/databases/slowsql/export")
def api_databases_slowsql_export():
    """慢 SQL 导出：format=html|xlsx（浏览器直接下载）。"""
    host = (request.args.get("host") or "").strip()
    port = (request.args.get("port") or "").strip()
    db_type = (request.args.get("type") or "").strip().lower()
    fmt = (request.args.get("format") or "html").strip().lower()
    try:
        limit = int(request.args.get("limit") or 50)
    except (TypeError, ValueError):
        limit = 50
    if not host:
        return jsonify({"ok": False, "error": "缺少 host 参数"}), 400
    entry = None
    for db in _read_databases_config():
        if db["host"] == host and (not port or str(db["port"]) == port):
            entry = db
            break
    if not entry:
        return jsonify({"ok": False, "error": "未找到该数据库配置"}), 404
    payload = {
        "host": entry["host"], "port": entry["port"], "type": entry.get("type") or db_type,
        "username": entry.get("username") or "", "password": entry.get("password") or "",
        "extra": entry.get("extra") or {},
        "slow_query_seconds": (load_config().get("thresholds", {}).get("database") or {}).get("slow_query_time", 3),
    }
    res = cc.fetch_slow_queries(payload, limit=limit)
    if not res.get("ok"):
        return jsonify({"ok": False, "error": res.get("error") or "获取慢 SQL 失败"}), 502
    items = res.get("items") or []
    ts = _dt.now().strftime("%Y%m%d_%H%M%S")
    title = "慢 SQL 报告 - %s:%s (%s)" % (entry["host"], entry["port"], entry.get("type") or "")
    if fmt in ("xlsx", "xls", "excel"):
        return _slowsql_xlsx_response(title, entry, res, items, ts)
    return _slowsql_html_response(title, entry, res, items, ts)


def _slowsql_html_response(title, entry, res, items, ts):
    """生成自包含的 HTML 慢 SQL 报告（可离线打开、可打印）。"""
    rows = []
    for i, x in enumerate(items, 1):
        rows.append(
            "<tr><td class='num'>%d</td><td class='sql'>%s</td><td class='num'>%s</td>"
            "<td class='num'>%s</td><td class='num'>%s</td></tr>" % (
                i,
                _html_escape(str(x.get("sql") or "")),
                x.get("count", 0),
                ("%.1f" % float(x.get("total_ms") or 0)),
                ("%.2f" % float(x.get("avg_ms") or 0)),
            )
        )
    if not rows:
        rows.append("<tr><td colspan='5' class='empty'>未捕获到慢 SQL</td></tr>")
    html = (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<title>" + _html_escape(title) + "</title><style>"
        "body{font-family:'Microsoft YaHei','Segoe UI',sans-serif;margin:24px;background:#f5f5f5;color:#1f2937}"
        ".report{max-width:1200px;margin:0 auto;background:#fff;padding:24px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.1)}"
        "h1{margin:0 0 6px;font-size:20px}"
        ".meta{color:#6b7280;font-size:13px;margin:0 0 16px}"
        "table{width:100%;border-collapse:collapse;font-size:13px}"
        "th,td{border:1px solid #e5e7eb;padding:8px 10px;text-align:left;vertical-align:top}"
        "th{background:#f9fafb;font-weight:600}"
        "td.num{text-align:right;white-space:nowrap}"
        "td.sql{font-family:Consolas,Monaco,monospace;font-size:12px;white-space:pre-wrap;word-break:break-all}"
        "td.empty{text-align:center;color:#9ca3af;padding:24px}"
        "tr:nth-child(even) td{background:#fafafa}"
        "</style></head><body><div class='report'>"
        "<h1>" + _html_escape(title) + "</h1>"
        "<p class='meta'>生成时间：" + ts + " ｜ 数据来源：" + _html_escape(str(res.get("source") or "-")) +
        " ｜ 记录数：" + str(len(items)) + "</p>"
        "<table><thead><tr><th style='width:50px'>#</th><th>SQL 文本</th><th style='width:90px'>执行次数</th>"
        "<th style='width:110px'>总耗时(ms)</th><th style='width:110px'>平均耗时(ms)</th></tr></thead>"
        "<tbody>" + "".join(rows) + "</tbody></table></div></body></html>"
    )
    resp = Response(html, mimetype="text/html; charset=utf-8")
    resp.headers["Content-Disposition"] = (
        "attachment; filename=\"slowsql_%s_%s_%s.html\"" % (entry["host"], entry["port"], ts))
    return resp


def _slowsql_xlsx_response(title, entry, res, items, ts):
    """生成 Excel(xlsx) 慢 SQL 报告。"""
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "慢SQL"
    headers = ["序号", "SQL 文本", "执行次数", "总耗时(ms)", "平均耗时(ms)"]
    ws.append(headers)
    for i, x in enumerate(items, 1):
        ws.append([
            i,
            str(x.get("sql") or ""),
            int(x.get("count") or 0),
            round(float(x.get("total_ms") or 0), 2),
            round(float(x.get("avg_ms") or 0), 2),
        ])
    head_fill = PatternFill("solid", fgColor="F3F4F6")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = head_fill
        cell.alignment = Alignment(vertical="center")
    widths = [6, 110, 12, 14, 14]
    for idx, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(idx)].width = w
    for row in ws.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:E%d" % (max(2, ws.max_row))

    info = wb.create_sheet("说明")
    info.append(["项目", "内容"])
    info.append(["数据库", "%s:%s" % (entry["host"], entry["port"])])
    info.append(["类型", entry.get("type") or "-"])
    info.append(["数据来源", str(res.get("source") or "-")])
    info.append(["生成时间", ts])
    info.append(["记录数", len(items)])
    info.append(["慢 SQL 阈值(秒)", res.get("slow_query_seconds") or 3])
    info.append(["超阈值条数", res.get("over_threshold_count") if res.get("over_threshold_count") is not None else 0])
    info.append(["说明", "按总耗时倒序的慢 SQL 列表；总耗时/平均耗时单位为毫秒"])
    info.column_dimensions["A"].width = 14
    info.column_dimensions["B"].width = 70

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    resp = Response(buf.getvalue(),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp.headers["Content-Disposition"] = (
        "attachment; filename=\"slowsql_%s_%s_%s.xlsx\"" % (entry["host"], entry["port"], ts))
    return resp


def _html_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


@app.route("/api/last")
def api_last_inspection():
    """上次巡检结果（页面打开时恢复展示）。"""
    return jsonify(_LAST_INSPECTION)

def get_database_detail_data(host, port):
    """获取数据库详情数据（含告警与建议），供 API 与导出共用。未找到配置返回 None。"""
    try:
        config = load_config()
        thresholds = config.get("thresholds", {})
        db_thresholds = thresholds.get("database", {})
        db_config = None
        for item in _read_databases_config():
            if (item.get("host") or "").strip() == host and str(item.get("port") or "").strip() == str(port).strip():
                db_config = item
                break
        if not db_config:
            return None
        db_info = check_database_connection(
            db_config["host"], db_config["port"],
            db_config["username"], db_config["password"], db_config["type"]
        )
        detail_info = {
            "host": db_config["host"],
            "port": db_config["port"],
            "type": db_config["type"],
            "status": check_database_status(db_info, thresholds),
            "connection_usage": db_info.get("connection_usage", 0),
            "slow_queries": db_info.get("slow_queries", 0),
            "cache_hit_rate": db_info.get("cache_hit_rate", 0),
            "max_connections": db_info.get("max_connections", 0),
            "current_connections": db_info.get("current_connections", 0),
            "database_count": db_info.get("database_count", 0),
            "databases": db_info.get("databases", []),
            "db_disk_size_gb": db_info.get("db_disk_size_gb", 0),
            "redis_used_memory_mb": db_info.get("redis_used_memory_mb", 0),
            "redis_uptime_seconds": db_info.get("redis_uptime_seconds", 0),
            "redis_uptime_days": db_info.get("redis_uptime_days", 0),
            "redis_version": db_info.get("redis_version", ""),
            "redis_role": db_info.get("redis_role", ""),
            "thresholds": db_thresholds,
            "alerts": [],
            "suggestions": [],
            "deep_items": [],
        }
        # 深度巡检项（性能与锁 / 主从与性能 / 手动项）
        deep_items = cc.check_database_deep({
            "host": db_config["host"], "port": db_config["port"],
            "username": db_config["username"], "password": db_config["password"],
            "type": db_config["type"],
            "extra": _db_extra_with_cluster(db_config.get("extra") or {},
                                            db_config["host"], db_config["port"]),
            "ssh": _db_host_ssh_info(db_config["host"]),
        }, backup_info=_load_backup_status().get(db_config["host"]),
            slow_query_seconds=(load_config().get("thresholds", {}).get("database") or {}).get("slow_query_time", 3))
        detail_info["deep_items"] = deep_items
        for it in deep_items:
            if it.get("status") in (cc.STATUS_BAD, cc.STATUS_WARN):
                detail_info["alerts"].append({"type": "deep", "level": "warning",
                                              "message": f"{it.get('name')}: {it.get('detail')}"})
            elif it.get("status") == cc.STATUS_MANUAL:
                detail_info["suggestions"].append({"issue": it.get("name"),
                                                   "suggestion": it.get("detail") or "请人工确认后填写结果"})
        if detail_info["status"] == "正常" and any(i.get("status") == cc.STATUS_WARN for i in deep_items):
            detail_info["status"] = "警告"
        if detail_info["connection_usage"] > db_thresholds.get("max_connections", 90):
            detail_info["alerts"].append({"type": "connection", "level": "warning",
                "message": f"连接使用率 {detail_info['connection_usage']}% 超过阈值 {db_thresholds.get('max_connections', 90)}%"})
            detail_info["suggestions"].append({"issue": "连接数过高", "suggestion": "1. 检查是否有连接泄漏；2. 优化应用连接池配置；3. 考虑增加max_connections参数；4. 检查长时间运行的查询"})
        if detail_info["cache_hit_rate"] > 0 and detail_info["cache_hit_rate"] < db_thresholds.get("cache_hit_rate", 70):
            detail_info["alerts"].append({"type": "cache", "level": "warning",
                "message": f"缓存命中率 {detail_info['cache_hit_rate']:.2f}% 低于阈值 {db_thresholds.get('cache_hit_rate', 70)}%"})
            detail_info["suggestions"].append({"issue": "缓存命中率低", "suggestion": "1. 增加InnoDB Buffer Pool大小；2. 优化查询语句，避免全表扫描；3. 检查索引是否合理；4. 考虑增加内存分配"})
        if detail_info["slow_queries"] > 0:
            detail_info["alerts"].append({"type": "performance", "level": "info", "message": f"存在 {detail_info['slow_queries']} 个慢查询"})
            detail_info["suggestions"].append({"issue": "慢查询", "suggestion": "1. 检查慢查询日志；2. 优化SQL语句；3. 添加合适的索引；4. 考虑分表或分区"})
        if not db_info.get("success", False):
            error_msg = db_info.get('error', '未知错误')
            if isinstance(error_msg, tuple):
                error_msg = str(error_msg[0]) if len(error_msg) > 0 else str(error_msg)
            elif not isinstance(error_msg, str):
                error_msg = str(error_msg)
            detail_info["alerts"].append({"type": "connection", "level": "error", "message": f"数据库连接失败: {error_msg}"})
            detail_info["suggestions"].append({"issue": "连接失败", "suggestion": "1. 检查数据库服务是否运行；2. 验证网络连接；3. 检查用户名密码是否正确；4. 确认防火墙设置"})
        return detail_info
    except Exception:
        return None


@app.route("/api/database/<host>/<port>/detail")
def api_database_detail(host, port):
    """获取数据库详细信息（整个数据库实例）"""
    data = get_database_detail_data(host, port)
    if data is None:
        return jsonify({"error": "数据库配置未找到"}), 404
    try:
        return jsonify(data)
    except Exception as e:
        error_detail = str(e.args[0]) if hasattr(e, 'args') and e.args else str(e)
        return jsonify({"error": error_detail}), 500

# ---------- 配置管理 API ----------
def _read_hosts_config():
    """读取主机配置列表。格式: ip:user:password:name(4段,端口22) 或 ip:port:user:password:name(5段)"""
    items = []
    if os.path.exists("hosts.txt"):
        with open("hosts.txt", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(":")
                ip = parts[0].strip()
                if not ip:
                    continue
                if len(parts) >= 5:
                    port = parts[1].strip() if parts[1].strip().isdigit() else "22"
                    username = parts[2].strip()
                    password = parts[3].strip()
                    name = parts[4].strip()
                else:
                    port = "22"
                    username = parts[1].strip() if len(parts) >= 2 else ""
                    password = parts[2].strip() if len(parts) >= 3 else ""
                    name = parts[3].strip() if len(parts) >= 4 else ""
                items.append({"ip": ip, "port": port, "username": username, "password": password, "name": name})
    return items

def _save_config(config):
    """保存配置到 config.json"""
    try:
        save_config_file(config)
        log.debug("config.json 已保存")
    except Exception as e:
        log.exception("保存 config.json 失败: %s", e)
        raise

def _sanitize_k8s_kubeconfigs(kubeconfigs):
    """规范化 kubeconfigs：name/content、inspect_ns_mode、namespaces。"""
    out = []
    if not isinstance(kubeconfigs, list):
        return out
    for item in kubeconfigs:
        if not isinstance(item, dict):
            continue
        name = (item.get("name") or "").strip()
        content = (item.get("content") or "").strip()
        if not name or not content:
            continue
        mode = item.get("inspect_ns_mode")
        if mode not in ("all", "selected"):
            mode = "all"
        ns = item.get("namespaces")
        if not isinstance(ns, list):
            ns = []
        ns = [str(x).strip() for x in ns if str(x).strip()]
        if mode == "all":
            ns = []
        out.append({
            "name": name,
            "content": content,
            "inspect_ns_mode": mode,
            "namespaces": ns,
        })
    return out


def _read_k8s_config():
    config = load_config()
    k8s = config.get("k8s") or {}
    kubeconfigs = k8s.get("kubeconfigs")
    if not isinstance(kubeconfigs, list):
        kubeconfigs = []
    legacy_wns = k8s.get("watch_namespaces")
    if not isinstance(legacy_wns, list):
        legacy_wns = []
    legacy_wns = [str(x).strip() for x in legacy_wns if str(x).strip()]

    out_kc = []
    for item in kubeconfigs:
        if not isinstance(item, dict):
            continue
        d = dict(item)
        name = (d.get("name") or "").strip()
        content = (d.get("content") or "").strip()
        if not name or not content:
            continue
        mode = d.get("inspect_ns_mode")
        ns = d.get("namespaces")
        if not isinstance(ns, list):
            ns = []
        ns = [str(x).strip() for x in ns if str(x).strip()]

        if mode == "selected":
            if not ns and legacy_wns:
                ns = legacy_wns[:]
        elif mode == "all":
            ns = []
        else:
            if legacy_wns:
                mode = "selected"
                ns = legacy_wns[:]
            else:
                mode = "all"
                ns = []
        d["inspect_ns_mode"] = mode
        d["namespaces"] = ns
        out_kc.append(d)
    try:
        rd = int(k8s.get("restart_abnormal_days", 3) or 3)
    except (TypeError, ValueError):
        rd = 3
    rd = max(1, min(365, rd))
    try:
        rct = int(k8s.get("restart_count_threshold", 5) or 5)
    except (TypeError, ValueError):
        rct = 5
    rct = max(1, min(10000, rct))
    try:
        cwd = int(k8s.get("cert_expiry_warn_days", 7) or 7)
    except (TypeError, ValueError):
        cwd = 7
    cwd = max(0, min(365, cwd))
    cus = str(k8s.get("cert_user_scope") or "all").strip().lower()
    if cus != "admin_only":
        cus = "all"
    return {
        "kubeconfigs": out_kc,
        "watch_namespaces": legacy_wns,
        "restart_abnormal_days": rd,
        "restart_count_threshold": rct,
        "cert_expiry_warn_days": cwd,
        "cert_user_scope": cus,
    }

def _write_k8s_config(data):
    config = load_config()
    k8s = config.get("k8s") or {}
    if not isinstance(k8s, dict):
        k8s = {}
    if "kubeconfigs" in data:
        k8s["kubeconfigs"] = _sanitize_k8s_kubeconfigs(data.get("kubeconfigs"))
    if "watch_namespaces" in data:
        raw = data.get("watch_namespaces")
        if isinstance(raw, str):
            wns = [x.strip() for x in raw.replace("，", ",").replace("\n", ",").split(",") if x.strip()]
        elif isinstance(raw, list):
            wns = [str(x).strip() for x in raw if str(x).strip()]
        else:
            wns = []
        k8s["watch_namespaces"] = wns
    if "restart_abnormal_days" in data:
        try:
            rd = int(data.get("restart_abnormal_days", 3) or 3)
        except (TypeError, ValueError):
            rd = 3
        k8s["restart_abnormal_days"] = max(1, min(365, rd))
    if "restart_count_threshold" in data:
        try:
            rct = int(data.get("restart_count_threshold", 5) or 5)
        except (TypeError, ValueError):
            rct = 5
        k8s["restart_count_threshold"] = max(1, min(10000, rct))
    if "cert_expiry_warn_days" in data:
        try:
            cwd = int(data.get("cert_expiry_warn_days", 7) or 7)
        except (TypeError, ValueError):
            cwd = 7
        k8s["cert_expiry_warn_days"] = max(0, min(365, cwd))
    if "cert_user_scope" in data:
        cus = str(data.get("cert_user_scope") or "all").strip().lower()
        k8s["cert_user_scope"] = "admin_only" if cus == "admin_only" else "all"
    config["k8s"] = k8s
    _save_config(config)

def _write_hosts_config(items):
    """写入主机配置。每行格式: IP:端口:账号:密码:名称，端口默认22"""
    with open("hosts.txt", "w", encoding="utf-8") as f:
        f.write("# 主机配置，每行一个。格式: IP:端口:账号:密码:名称（端口默认22）\n")
        for item in items:
            ip = item.get("ip", "").strip()
            if not ip:
                continue
            port = str(item.get("port", "22") or "22").strip() or "22"
            username = item.get("username", "").strip()
            password = item.get("password", "").strip()
            name = item.get("name", "").strip()
            f.write(f"{ip}:{port}:{username}:{password}:{name}\n")

def _write_middleware_config(items):
    """写入中间件配置（地址写 middleware.txt，凭据写 config.json）"""
    with open("middleware.txt", "w", encoding="utf-8") as f:
        f.write("# 中间件配置，格式: IP:端口 或 IP:端口:名称 或 IP:端口:名称:来源(process/k8s)\n")
        for item in items:
            ip = item.get("ip", "").strip()
            port = item.get("port", "").strip()
            name = item.get("name", "").strip()
            via = (item.get("via") or "").strip()
            if ip and port:
                if name:
                    f.write(f"{ip}:{port}:{name}" + (f":{via}" if via else "") + "\n")
                else:
                    f.write(f"{ip}:{port}\n")
    # 凭据单独存放（middleware.txt 格式保持不变）；与既有凭据合并，避免重建条目时丢失
    try:
        config = load_config()
        creds = dict(config.get("middleware_credentials") or {})
        for item in items:
            u = (item.get("username") or "").strip()
            p = item.get("password") or ""
            if u or p:
                key = "%s:%s" % (item.get("ip", "").strip(), item.get("port", "").strip())
                prev = creds.get(key) or {}
                creds[key] = {"username": u, "password": p,
                               "service_host": (item.get("service_host") or prev.get("service_host") or ""),
                               "service_port": (item.get("service_port") or prev.get("service_port") or "")}
        config["middleware_credentials"] = creds
        _save_config(config)
    except Exception as e:
        log.warning("中间件凭据保存失败: %s", e)

_MW_TYPE_KEYWORDS = {
    "elasticsearch": ["elasticsearch", "elastic"],
    "nacos": ["nacos"],
    "redis": ["redis"],
    "rocketmq": ["rocketmq"],
    "cassandra": ["cassandra"],
    "nginx": ["nginx"],
    "kafka": ["kafka"],
    "xxl-job": ["xxl-job", "xxljob", "xxl"],
    "emqx": ["emqx"],
}


def _middleware_type_of(name, port=None):
    """按端口/名称判断中间件类型（用于给中间件补凭据、拉起深度巡检）。"""
    low = (name or "").strip().lower()
    try:
        p = int(str(port or 0))
    except (TypeError, ValueError):
        p = 0
    if p and p in COMPONENT_PORT_TYPES:
        return COMPONENT_PORT_TYPES[p]
    if not low:
        return None
    if cc._is_monitoring_name(low):
        return None
    for t, kws in _MW_TYPE_KEYWORDS.items():
        if any(k in low for k in kws):
            return t
    return None


def _read_databases_config():
    """读取数据库配置列表"""
    items = []
    if os.path.exists("databases.txt"):
        with open("databases.txt", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(":")
                if len(parts) >= 5:
                    extra = {}
                    if len(parts) >= 6:
                        try:
                            extra = json.loads(parts[5].strip()) if parts[5].strip() else {}
                        except Exception:
                            extra = {}
                    if not isinstance(extra, dict):
                        extra = {}
                    items.append({
                        "host": parts[0].strip(),
                        "port": parts[1].strip(),
                        "username": parts[2].strip(),
                        "password": parts[3].strip(),
                        "type": parts[4].strip(),
                        "extra": extra
                    })
    return items

def _write_databases_config(items):
    """写入数据库配置"""
    with open("databases.txt", "w", encoding="utf-8") as f:
        f.write("# 数据库配置格式: host:port:username:password:type\n")
        f.write("# type支持: mysql, postgresql, mongodb, redis\n")
        for item in items:
            host = item.get("host", "").strip()
            port = item.get("port", "").strip()
            username = item.get("username", "").strip()
            password = item.get("password", "").strip()
            db_type = item.get("type", "mysql").strip()
            extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
            if host and port and username is not None:
                suffix = (":" + json.dumps(extra, ensure_ascii=False)) if extra else ""
                f.write(f"{host}:{port}:{username}:{password}:{db_type}{suffix}\n")

@app.route("/api/config/hosts", methods=["GET"])
def api_config_hosts_list():
    return jsonify(_read_hosts_config())

@app.route("/api/config/k8s", methods=["GET"])
def api_config_k8s_get():
    return jsonify(_read_k8s_config())

@app.route("/api/config/k8s", methods=["PUT"])
def api_config_k8s_put():
    try:
        data = request.get_json() or {}
        _write_k8s_config(data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/settings", methods=["GET"])
def api_config_settings_get():
    """获取全局设置（如仪表盘标题）"""
    config = load_config()
    return jsonify({"dashboard_title": (config.get("dashboard_title") or "运维巡检仪表盘").strip()})


@app.route("/api/config/settings", methods=["PUT"])
def api_config_settings_put():
    """保存全局设置"""
    try:
        data = request.get_json() or {}
        title = (data.get("dashboard_title") or "").strip()
        config = load_config()
        config["dashboard_title"] = title or "运维巡检仪表盘"
        _save_config(config)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/thresholds", methods=["GET"])
def api_config_thresholds_get():
    """获取主机巡检阈值（CPU、内存、磁盘、磁盘巡检挂载点列表）"""
    config = load_config()
    th = config.get("thresholds") or {}
    mounts = th.get("disk_watch_mounts")
    if not isinstance(mounts, list) or len(mounts) == 0:
        mounts = ["/", "/data", "/var", "/usr", "/home"]
    else:
        mounts = [str(x).strip() for x in mounts if str(x).strip()]
    dbth = th.get("database") or {}
    try:
        slow_query_time = float(dbth.get("slow_query_time", 3))
    except (TypeError, ValueError):
        slow_query_time = 3.0
    if slow_query_time <= 0:
        slow_query_time = 3.0
    try:
        growth = float((th.get("resource_growth_percent", 1)))
    except (TypeError, ValueError):
        growth = 1.0
    if growth < 0:
        growth = 0.0
    growth_items = {}
    for key in ("cpu", "memory", "disk"):
        raw = th.get("%s_growth_percent" % key)
        if raw is None or raw == "":
            continue
        try:
            growth_items[key] = max(0.0, float(raw))
        except (TypeError, ValueError):
            pass
    return jsonify({
        "cpu": int(th.get("cpu", 80)) if th.get("cpu") is not None else 80,
        "memory": int(th.get("memory", 80)) if th.get("memory") is not None else 80,
        "disk": int(th.get("disk", 85)) if th.get("disk") is not None else 85,
        "disk_watch_mounts": mounts,
        "slow_query_time": slow_query_time,
        "resource_growth_percent": growth,
        "resource_growth_items": growth_items,
    })


@app.route("/api/config/thresholds", methods=["PUT"])
def api_config_thresholds_put():
    """保存主机巡检阈值（CPU、内存、磁盘），不影响 database 子配置"""
    try:
        data = request.get_json() or {}
        config = load_config()
        if "thresholds" not in config or not isinstance(config["thresholds"], dict):
            config["thresholds"] = {}
        th = config["thresholds"]
        cpu = data.get("cpu")
        memory = data.get("memory")
        disk = data.get("disk")
        if cpu is not None:
            val = int(cpu)
            if 0 <= val <= 100:
                th["cpu"] = val
            else:
                return jsonify({"ok": False, "error": "CPU 阈值须为 0–100"}), 400
        if memory is not None:
            val = int(memory)
            if 0 <= val <= 100:
                th["memory"] = val
            else:
                return jsonify({"ok": False, "error": "内存阈值须为 0–100"}), 400
        if disk is not None:
            val = int(disk)
            if 0 <= val <= 100:
                th["disk"] = val
            else:
                return jsonify({"ok": False, "error": "磁盘阈值须为 0–100"}), 400
        if "resource_growth_percent" in data:
            try:
                val = float(data.get("resource_growth_percent"))
            except (TypeError, ValueError):
                return jsonify({"ok": False, "error": "资源增长阈值须为数值"}), 400
            if val < 0 or val > 100:
                return jsonify({"ok": False, "error": "资源增长阈值须为 0–100 个百分点"}), 400
            th["resource_growth_percent"] = val
        if isinstance(data.get("resource_growth_items"), dict):
            items = data.get("resource_growth_items")
            for key in ("cpu", "memory", "disk"):
                if key not in items:
                    continue
                try:
                    val = float(items.get(key))
                except (TypeError, ValueError):
                    return jsonify({"ok": False, "error": "资源增长阈值须为数值"}), 400
                if val < 0 or val > 100:
                    return jsonify({"ok": False, "error": "资源增长阈值须为 0–100 个百分点"}), 400
                th["%s_growth_percent" % key] = val
        if "disk_watch_mounts" in data:
            raw = data.get("disk_watch_mounts")
            if isinstance(raw, str):
                mounts = [x.strip() for x in raw.replace("，", ",").replace("\n", ",").split(",") if x.strip()]
            elif isinstance(raw, list):
                mounts = [str(x).strip() for x in raw if str(x).strip()]
            else:
                mounts = []
            if not mounts:
                return jsonify({"ok": False, "error": "至少保留一个磁盘巡检挂载点"}), 400
            th["disk_watch_mounts"] = mounts
        if "slow_query_time" in data:
            raw = data.get("slow_query_time")
            try:
                val = float(raw)
            except (TypeError, ValueError):
                return jsonify({"ok": False, "error": "慢 SQL 阈值须为大于 0 的数字"}), 400
            if val <= 0 or val > 3600:
                return jsonify({"ok": False, "error": "慢 SQL 阈值须为 0–3600 秒之间的数值"}), 400
            dbth = th.get("database") if isinstance(th.get("database"), dict) else {}
            dbth["slow_query_time"] = val
            th["database"] = dbth
        config["thresholds"] = th
        _save_config(config)
        return jsonify({"ok": True})
    except (ValueError, TypeError) as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/schedule/status", methods=["GET"])
def api_config_schedule_status():
    """查看定时巡检调度器是否运行及下次执行时间（用于验证）"""
    global _scheduler
    if not HAS_APSCHEDULER:
        return jsonify({"ok": True, "apscheduler": False, "scheduler_running": False, "jobs": [], "hint": "未安装 APScheduler"})
    if _scheduler is None:
        return jsonify({
            "ok": True,
            "apscheduler": True,
            "scheduler_running": False,
            "jobs": [],
            "hint": "调度器未启动（检查 schedule.enabled 或进程是否为主进程）",
        })
    jobs = []
    try:
        for j in _scheduler.get_jobs():
            jobs.append({
                "id": j.id,
                "next_run_time": j.next_run_time.isoformat() if j.next_run_time else None,
                "trigger": str(j.trigger),
            })
    except Exception as e:
        jobs = [{"error": str(e)}]
    return jsonify({
        "ok": True,
        "apscheduler": True,
        "scheduler_running": _scheduler.running,
        "jobs": jobs,
    })


@app.route("/api/config/hosts", methods=["POST"])
def api_config_hosts_add():
    try:
        data = request.get_json() or {}
        items = data.get("items", [])
        if isinstance(items, dict):
            items = [items]
        current = _read_hosts_config()
        seen = {x["ip"] for x in current}
        for item in items:
            ip = (item.get("ip") or "").strip()
            if ip and ip not in seen:
                seen.add(ip)
                port = str(item.get("port", "22") or "22").strip() or "22"
                current.append({
                    "ip": ip,
                    "port": port,
                    "username": (item.get("username") or "").strip(),
                    "password": (item.get("password") or "").strip(),
                    "name": (item.get("name") or "").strip()
                })
        _write_hosts_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/hosts", methods=["PUT"])
def api_config_hosts_update():
    try:
        data = request.get_json() or {}
        old_ip = (data.get("old_ip") or data.get("ip") or "").strip()
        ip = (data.get("ip") or old_ip).strip()
        port = str(data.get("port", "22") or "22").strip() or "22"
        username = (data.get("username") or "").strip()
        password = (data.get("password") or "").strip()
        name = (data.get("name") or "").strip()
        current = _read_hosts_config()
        for i, x in enumerate(current):
            if x["ip"] == old_ip:
                current[i] = {"ip": ip, "port": port, "username": username, "password": password, "name": name}
                break
        _write_hosts_config(current)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/hosts", methods=["DELETE"])
def api_config_hosts_delete():
    try:
        data = request.get_json() or {}
        ips = data.get("ips", data.get("ip"))
        if ips is None:
            ips = []
        if isinstance(ips, str):
            ips = [ips]
        ips = [x.strip() for x in ips if x and str(x).strip()]
        current = [x for x in _read_hosts_config() if x["ip"] not in ips]
        _write_hosts_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/reset", methods=["POST"])
def api_config_reset():
    """重置配置：可选 hosts / middleware / k8s / databases / components，置为空/初始状态"""
    try:
        data = request.get_json() or {}
        if data.get("hosts"):
            _write_hosts_config([])
        if data.get("middleware"):
            _write_middleware_config([])
        if data.get("databases"):
            _write_databases_config([])
        if data.get("components"):
            _write_components_config([])
        if data.get("k8s"):
            config = load_config()
            k8s = config.get("k8s") or {}
            k8s["kubeconfigs"] = []
            k8s["watch_namespaces"] = []
            config["k8s"] = k8s
            _save_config(config)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ---------- 组件配置管理 ----------
@app.route("/api/components")
def api_components():
    data = collect_components()
    _cache_last("components", data)
    return jsonify(data)


# ---------- 安全类巡检（每日安全巡检清单） ----------
def _db_like_type(name, port=None):
    """判断一个中间件条目实际属于数据库（MySQL/Cassandra 等），用于从中间件归类到数据库。

    注意：Redis 按业务要求保留在「中间件」清单中（深度巡检由中间件派生的组件执行）。
    """
    low = (name or "").strip().lower()
    try:
        p = int(str(port or 0))
    except (TypeError, ValueError):
        p = 0
    if p in (3306, 33060):
        return "mysql"
    if p in (7000, 7001, 9042, 9160):
        return "cassandra"
    if p in (5432,):
        return "postgresql"
    if "mysql" in low or "mariadb" in low:
        return "mysql"
    if "cassandra" in low:
        return "cassandra"
    if "postgres" in low:
        return "postgresql"
    return None


def _read_middleware_config():
    """中间件清单：ip / port / name + 账号密码（凭据存 config.json 的 middleware_credentials）。
    去掉监控类与无法识别名称的条目。"""
    items = []
    for line in _read_lines_any_encoding("middleware.txt"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(":")
        if len(parts) < 2:
            continue
        ip, port = parts[0].strip(), parts[1].strip()
        name = parts[2].strip() if len(parts) >= 3 else ""
        via = parts[3].strip() if len(parts) >= 4 else ""
        if not ip or not port:
            continue
        if _is_generic_mw_name(name):
            continue
        if cc._is_monitoring_name(name):
            continue
        # MySQL / Cassandra 等归入「数据库」，不再出现在中间件清单
        if _db_like_type(name, port):
            continue
        items.append({"ip": ip, "port": port, "name": name, "via": via})
    creds = {}
    try:
        creds = (load_config().get("middleware_credentials") or {})
    except Exception:
        creds = {}
    for it in items:
        c = creds.get("%s:%s" % (it.get("ip"), it.get("port"))) or {}
        it["username"] = (c.get("username") or "").strip()
        it["password"] = c.get("password") or ""
        # 集群内服务地址（ConfigMap 中的 HOST/PORT）：K8s 部署的服务在集群外无法用节点 IP 直连
        it["service_host"] = c.get("service_host") or ""
        it["service_port"] = c.get("service_port") or ""
    return items


@app.route("/api/security", methods=["GET"])
def api_security_get():
    """返回最近一次安全类巡检结果（不触发执行）。"""
    data = _LAST_INSPECTION.get("security")
    if not data:
        return jsonify({"ok": True, "has_data": False, "generated_at": "",
                        "summary": {"total": 0, "abnormal": 0, "warn": 0, "stats": {}},
                        "groups": [], "assets": [], "items": []})
    out = dict(data)
    out["has_data"] = True
    return jsonify(out)


@app.route("/api/security", methods=["POST"])
def api_security_run():
    """按《每日安全巡检清单》执行安全类巡检（耗时较长，建议手动触发）。"""
    try:
        config = load_config()
        ssh_cfg = config.get("ssh") or {}
        hosts = []
        for h in _read_hosts_config():
            hosts.append({
                "ip": h.get("ip"), "port": h.get("port") or 22,
                "username": h.get("username") or ssh_cfg.get("username") or "root",
                "password": h.get("password") or ssh_cfg.get("password") or "",
                "name": h.get("name") or "",
            })
        res = sc.run_security_inspection(
            hosts=hosts,
            middlewares=_read_middleware_config(),
            databases=_read_databases_config(),
            ssh_defaults=ssh_cfg,
            components=_read_components_config(),
        )
        _cache_last("security", res)
        return jsonify(res)
    except Exception as e:
        return jsonify({"ok": False, "error": "%s: %s" % (type(e).__name__, e)}), 500


@app.route("/api/config/components", methods=["GET"])
def api_config_components_list():
    return jsonify(_read_components_config())


@app.route("/api/config/components", methods=["POST"])
def api_config_components_add():
    try:
        data = request.get_json() or {}
        items = data.get("items", [])
        if isinstance(items, dict):
            items = [items]
        current = _read_components_config()
        seen = {(x["type"], x["host"], str(x["port"])) for x in current}
        n = 0
        for item in items:
            s = _sanitize_component(item)
            if not s:
                continue
            key = (s["type"], s["host"], str(s["port"]))
            if key not in seen:
                seen.add(key)
                n += 1
                current.append(s)
        _write_components_config(current)
        return jsonify({"ok": True, "count": len(current), "imported": n})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/components", methods=["PUT"])
def api_config_components_update():
    try:
        data = request.get_json() or {}
        cid = (data.get("id") or "").strip()
        current = _read_components_config()
        target = None
        for i, x in enumerate(current):
            if x["id"] == cid:
                target = i
                break
        if target is None:
            return jsonify({"ok": False, "error": "组件不存在"}), 404
        merged = dict(current[target])
        for k in ("name", "type", "host", "port", "username", "password",
                  "ssh_port", "ssh_user", "ssh_password"):
            if k in data:
                merged[k] = data.get(k)
        if "enabled" in data:
            merged["enabled"] = bool(data.get("enabled"))
        if "extra" in data:
            merged["extra"] = data.get("extra") if isinstance(data.get("extra"), dict) else {}
        if "manual_items" in data:
            merged["manual_items"] = data.get("manual_items") or []
        s = _sanitize_component(merged)
        if not s:
            return jsonify({"ok": False, "error": "字段非法（名称/类型必填）"}), 400
        s["id"] = cid
        current[target] = s
        _write_components_config(current)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/components", methods=["DELETE"])
def api_config_components_delete():
    try:
        data = request.get_json() or {}
        ids = data.get("ids") or []
        if isinstance(ids, str):
            ids = [ids]
        ids = [str(x).strip() for x in ids if str(x).strip()]
        current = [x for x in _read_components_config() if x["id"] not in ids]
        _write_components_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# 钉钉 / JSON / 报告推送共用每日次数（任一路成功计 1）
SHARED_PUSH_STATE_FILE = "shared_push_state.json"


def _shared_push_daily_get():
    """获取当日已推送次数（钉钉+JSON+报告合计）；若日期不是今天则视为 0"""
    today = _dt.now().strftime("%Y-%m-%d")
    try:
        if os.path.exists(SHARED_PUSH_STATE_FILE):
            with open(SHARED_PUSH_STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            if state.get("date") == today:
                return int(state.get("count", 0) or 0)
    except Exception:
        pass
    return 0


def _shared_push_daily_inc():
    """共用推送次数 +1 并写回"""
    today = _dt.now().strftime("%Y-%m-%d")
    count = _shared_push_daily_get() + 1
    try:
        with open(SHARED_PUSH_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"date": today, "count": count}, f, ensure_ascii=False)
    except Exception:
        pass


def _dingtalk_sign(secret):
    """钉钉机器人加签：返回 (timestamp, sign) 用于 URL 参数"""
    import hmac
    import hashlib
    import base64
    import urllib.parse
    ts = str(round(time.time() * 1000))
    string_to_sign = ts + "\n" + (secret or "")
    sign = base64.b64encode(
        hmac.new((secret or "").encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")
    return ts, urllib.parse.quote_plus(sign)


def _safe_dir_name(name):
    """与 report_receiver 一致：将 sourceSystem 转为安全目录名。"""
    name = (name or "unknown").strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = name.strip(". ") or "unknown"
    return name[:128]


def _dingtalk_report_link(config):
    """钉钉告警底部展示的内网报告地址。
    以报告接收端（patrol_report.receiver_url）为准，保证「推到哪里就看哪里」；
    未配置接收端时才回退到 dingtalk.report_view_base_url。"""
    dd = config.get("dingtalk") or {}
    pr = config.get("patrol_report") or {}
    recv = (pr.get("receiver_url") or "").strip()
    base = ""
    if recv:
        base = re.sub(r"/api/patrol/report/?$", "", recv, flags=re.I).rstrip("/")
    if not base:
        base = (dd.get("report_view_base_url") or "").strip().rstrip("/")
    if not base:
        return None
    title = (config.get("dashboard_title") or "运维巡检仪表盘").strip()
    slug = _safe_dir_name(title)
    today = _dt.now().strftime("%Y-%m-%d")
    pr = config.get("patrol_report") or {}
    api_key = (pr.get("receiver_api_key") or "").strip()
    qs = []
    if api_key:
        qs.append(f"api_key={urllib.parse.quote(api_key, safe='')}")
    qs.append(f"date={today}")
        # 优先使用接收端返回的 report_id 展示具体报告（/ui/view/<id>），与基线程序一致；
    # 未推送过报告时才回退到 /ui/source/<项目名> 列表页。
    report_id = ""
    try:
        report_id = str((prp.get_last_status() or {}).get("last_report_id") or "").strip()
    except Exception:
        report_id = ""
    if report_id:
        return f"{base}/ui/view/{urllib.parse.quote(report_id, safe='')}?" + "&".join(qs)
    return f"{base}/ui/source/{urllib.parse.quote(slug)}?" + "&".join(qs)


def _send_dingtalk_alert(webhook_url, secret, summary, at_all=False, at_mobiles=None, project_title=None, config=None, has_abnormal=True):
    """发送钉钉告警（Markdown）。project_title 为仪表盘/项目名称（来自 dashboard_title）。"""
    if not webhook_url or not webhook_url.strip():
        return False, "webhook_url 为空"
    url = webhook_url.strip()
    if secret and secret.strip():
        ts, sign = _dingtalk_sign(secret.strip())
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}timestamp={ts}&sign={sign}"
    title = (project_title or "").strip() or "IOC 巡检"
    head = f"{title} · 巡检异常告警" if has_abnormal else f"{title} · 巡检结果"
    lines = [
        f"## {head}",
        "",
        f"**时间**: {_dt.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "| 类型 | 总数 | 正常 | 异常 |",
        "| --- | --- | --- | --- |",
    ]
    for key, label in [("host", "主机"), ("middleware", "中间件"), ("k8s", "K8S"), ("database", "数据库")]:
        if key == "middleware":
            # 组件巡检已并入中间件类别，统计合并后不再单列「组件」行
            s = dict(summary.get("middleware") or {})
            comp = summary.get("component") or {}
            if comp:
                s["total"] = int(s.get("total", 0) or 0) + int(comp.get("total", 0) or 0)
                s["normal"] = int(s.get("normal", 0) or 0) + int(comp.get("normal", 0) or 0)
                s["abnormal"] = int(s.get("abnormal", 0) or 0) + int(comp.get("abnormal", 0) or 0)
        else:
            if key not in summary:
                continue
            s = summary.get(key, {})
        total = s.get("total", 0)
        normal = s.get("normal", 0)
        abnormal = s.get("abnormal", 0)
        lines.append(f"| {label} | {total} | {normal} | {abnormal} |")
    ce = summary.get("k8s_cert_expiry") or {}
    citems = ce.get("items") if isinstance(ce.get("items"), list) else []
    if citems:
        lines.append("")
        lines.append("### K8S 客户端证书到期预警")
        wd = int(ce.get("warn_days", 7) or 7)
        lines.append(f"（阈值：{wd} 天内到期或已过期）")
        for it in citems:
            if not isinstance(it, dict):
                continue
            cnm = str(it.get("cluster", "") or "")
            usr = str(it.get("user", "") or "").strip()
            dl = it.get("days_left")
            na = str(it.get("not_after", "") or "")
            ubit = f"（用户 {usr}）" if usr else ""
            try:
                dli = int(dl)
            except (TypeError, ValueError):
                dli = 0
            if dli < 0:
                lines.append(f"- **{cnm}**{ubit}：已过期 **{abs(dli)}** 天，到期时间 `{na}`")
            elif dli == 0:
                lines.append(f"- **{cnm}**{ubit}：今日到期，`{na}`")
            else:
                lines.append(f"- **{cnm}**{ubit}：剩余 **{dli}** 天，`{na}`")
    if config:
        link = _dingtalk_report_link(config)
        if link:
            lines.append("")
            lines.append(f"**内网报告**: [{link}]({link})")
    text = "\n".join(lines)
    md_title = f"{title} · 巡检异常" if has_abnormal else f"{title} · 巡检结果"
    body = {
        "msgtype": "markdown",
        "markdown": {"title": md_title, "text": text},
    }
    if at_all:
        body["at"] = {"isAtAll": True}
    elif at_mobiles and isinstance(at_mobiles, list) and len(at_mobiles) > 0:
        body["at"] = {"atMobiles": [str(m).strip() for m in at_mobiles if str(m).strip()], "isAtAll": False}
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST")
        req.add_header("Content-Type", "application/json; charset=utf-8")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status != 200:
                log.warning("钉钉 HTTP %s", resp.status)
                return False, f"HTTP {resp.status}"
            r = json.loads(resp.read().decode("utf-8"))
            if r.get("errcode") != 0:
                errmsg = r.get("errmsg", "未知错误")
                log.warning("钉钉 API 错误 errcode=%s errmsg=%s", r.get("errcode"), errmsg)
                return False, errmsg
            log.info("钉钉告警已发送 title=%s", title)
            return True, None
    except Exception as e:
        log.warning("钉钉发送异常: %s", e)
        return False, str(e)


def _deep_merge_dict(base, overlay):
    """深度合并字典，overlay 覆盖 base。"""
    if not isinstance(base, dict):
        base = {}
    if not isinstance(overlay, dict):
        return base
    out = dict(base)
    for k, v in overlay.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge_dict(out[k], v)
        else:
            out[k] = v
    return out


def _build_abnormal_detail_text(summary):
    """根据 summary 生成 abnormalDetail 文案（数据库警告单列，不计入异常）。"""
    parts = []
    for key, label in [("host", "主机"), ("middleware", "中间件"), ("k8s", "K8S"), ("database", "数据库")]:
        ab = int((summary.get(key) or {}).get("abnormal", 0) or 0)
        if key == "middleware":
            ab += int((summary.get("component") or {}).get("abnormal", 0) or 0)
        if ab > 0:
            parts.append(f"{label}异常: {ab}个")
    dbw = int((summary.get("database") or {}).get("warning", 0) or 0)
    if dbw > 0:
        parts.append(f"数据库警告: {dbw}个（深度检查项超阈值，实例未宕机）")
    ce = summary.get("k8s_cert_expiry") or {}
    cn = int(ce.get("alert_count", 0) or 0)
    if cn > 0:
        parts.append(f"K8S客户端证书到期预警: {cn}项")
    return "；".join(parts) if parts else "无"


def _build_alert_webhook_payload(summary, config):
    """构造告警平台 JSON 正文；payload_extra 与 payload_template 用于扩展/覆盖。
    sourceSystem 与 config 中 dashboard_title（仪表盘标题）一致。
    深度合并时：对象键会递归合并；若某键对应值为列表/标量，则整段被 overlay 替换（categories 需写完整数组才能「追加」自定义项）。"""
    aw = config.get("alert_webhook") or {}
    now_str = _dt.now().strftime("%Y-%m-%d %H:%M:%S")
    dashboard_title = (config.get("dashboard_title") or "运维巡检仪表盘").strip()
    categories = []
    for key, label in [("host", "主机"), ("middleware", "中间件"), ("k8s", "K8S"), ("database", "数据库")]:
        s = summary.get(key) or {}
        if key == "middleware":
            # 组件巡检并入中间件类别
            comp = summary.get("component") or {}
            s = {
                "total": int(s.get("total", 0) or 0) + int(comp.get("total", 0) or 0),
                "normal": int(s.get("normal", 0) or 0) + int(comp.get("normal", 0) or 0),
                "abnormal": int(s.get("abnormal", 0) or 0) + int(comp.get("abnormal", 0) or 0),
                "warning": int(s.get("warning", 0) or 0) + int(comp.get("warning", 0) or 0),
            }
        categories.append({
            "type": label,
            "total": int(s.get("total", 0) or 0),
            "normal": int(s.get("normal", 0) or 0),
            "abnormal": int(s.get("abnormal", 0) or 0),
            "warning": int(s.get("warning", 0) or 0),
        })
    total_abnormal = sum(c["abnormal"] + c.get("warning", 0) for c in categories)
    total_abnormal += int((summary.get("k8s_cert_expiry") or {}).get("alert_count", 0) or 0)
    payload = {
        "alertType": (aw.get("alert_type") or "SYSTEM_INSPECTION").strip(),
        "sourceSystem": dashboard_title,
        "alertTime": now_str,
        "title": (aw.get("title") or "巡检异常告警").strip(),
        "summary": {
            "inspectionTime": now_str,
            "categories": categories,
            "totalAbnormal": int(total_abnormal),
            "abnormalDetail": _build_abnormal_detail_text(summary),
        },
    }
    extra = aw.get("payload_extra")
    if isinstance(extra, dict) and extra:
        payload = _deep_merge_dict(payload, extra)
    report_link = _dingtalk_report_link(config)
    if report_link:
        payload["url"] = report_link
    tpl = aw.get("payload_template")
    if isinstance(tpl, str) and tpl.strip():
        try:
            tpl_obj = json.loads(tpl)
            if isinstance(tpl_obj, dict):
                payload = _deep_merge_dict(payload, tpl_obj)
        except Exception:
            pass
    return payload


def _evaluate_alert_webhook_response(http_status, body_text):
    """判断告警平台 HTTP 响应是否业务成功（兼容 HTTP 200 + success:false）。"""
    status = int(http_status or 0)
    body_text = (body_text or "").strip()
    if status >= 400:
        return False, f"HTTP {status}" + (f": {body_text[:500]}" if body_text else "")
    if not body_text:
        return True, None
    try:
        data = json.loads(body_text)
    except json.JSONDecodeError:
        return True, None
    if not isinstance(data, dict):
        return True, None
    if data.get("success") is False:
        msg = (
            data.get("msg")
            or data.get("message")
            or data.get("returnMsg")
            or data.get("errMsg")
            or body_text[:500]
        )
        return False, f"业务返回 success=false: {msg}"
    rc = str(data.get("returnCode") or data.get("code") or "").strip()
    if rc and rc.lower() in ("exception", "error", "fail", "failed"):
        msg = data.get("returnMsg") or data.get("msg") or data.get("message") or body_text[:500]
        return False, f"业务返回 returnCode={rc}: {msg}"
    st = data.get("status")
    if st is not None:
        try:
            if int(st) >= 400:
                msg = data.get("msg") or data.get("message") or body_text[:500]
                return False, f"业务返回 status={st}: {msg}"
        except (TypeError, ValueError):
            pass
    if data.get("ok") is False:
        return False, data.get("error") or data.get("msg") or "业务返回 ok=false"
    return True, None


def _send_alert_webhook(url, payload, headers=None):
    """POST JSON 到告警地址。返回 (ok, error_msg)。"""
    if not url or not str(url).strip():
        return False, "url 为空"
    url = str(url).strip()
    try:
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body_bytes, method="POST")
        req.add_header("Content-Type", "application/json; charset=utf-8")
        if headers and isinstance(headers, dict):
            for k, v in headers.items():
                ks = str(k).strip()
                if ks and v is not None:
                    req.add_header(ks, str(v))
        log.info(
            "JSON 告警请求 url=%s alertType=%s sourceSystem=%s opsProjectCode=%s hasUrl=%s bodyBytes=%s",
            url,
            payload.get("alertType"),
            payload.get("sourceSystem"),
            payload.get("opsProjectCode"),
            bool(payload.get("url")),
            len(body_bytes),
        )
        http_status = 0
        resp_body = ""
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                http_status = int(getattr(resp, "status", 0) or 0)
                resp_body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            http_status = int(e.code or 0)
            try:
                resp_body = e.read().decode("utf-8", errors="replace")
            except Exception:
                resp_body = str(e)
            log.warning(
                "JSON 告警 HTTP 错误 status=%s url=%s body=%s",
                http_status,
                url,
                resp_body[:2000] if resp_body else "",
            )
        snippet = (resp_body[:2000] + "...") if len(resp_body) > 2000 else resp_body
        ok, biz_err = _evaluate_alert_webhook_response(http_status, resp_body)
        if ok:
            log.info(
                "JSON 告警发送成功 status=%s url=%s response=%s",
                http_status,
                url,
                snippet or "(empty)",
            )
            return True, None
        log.error(
            "JSON 告警发送失败 status=%s url=%s error=%s response=%s",
            http_status,
            url,
            biz_err,
            snippet or "(empty)",
        )
        return False, biz_err
    except Exception as e:
        log.exception("JSON 告警请求异常 url=%s: %s", url, e)
        return False, str(e)


def _now_in_hour_window(now_h, start_h, end_h):
    """判断当前小时是否在 [start_h, end_h] 闭区间内（0–23）。"""
    start_h = max(0, min(23, int(start_h)))
    end_h = max(0, min(23, int(end_h)))
    if start_h > end_h:
        start_h, end_h = end_h, start_h
    return start_h <= now_h <= end_h


@app.route("/api/config/dingtalk", methods=["GET"])
def api_config_dingtalk_get():
    """获取钉钉告警配置（时段/间隔/次数统一在 schedule）"""
    config = load_config()
    dd = config.get("dingtalk") or {}
    sch = config.get("schedule") or {}
    start_h, end_h, interval = _schedule_hours_from_config(sch)
    at_mobiles = dd.get("at_mobiles")
    if not isinstance(at_mobiles, list):
        at_mobiles = [x.strip() for x in str(at_mobiles or "").replace("，", ",").split(",") if x.strip()]
    return jsonify({
        "webhook_url": dd.get("webhook_url", ""),
        "secret": dd.get("secret", ""),
        "enabled": bool(dd.get("enabled")),
        "start_hour": start_h,
        "end_hour": end_h,
        "alert_interval_hours": interval,
        "interval_enabled": bool(sch.get("interval_enabled", False)),
        "fixed_times": _normalize_fixed_times_list(sch.get("fixed_times")),
        "at_all": bool(dd.get("at_all")),
        "at_mobiles": at_mobiles,
        "at_mobiles_str": ",".join(at_mobiles) if at_mobiles else "",
        "max_alerts_per_day": int(sch.get("max_pushes_per_day", 10) or 0),
        "report_view_base_url": (dd.get("report_view_base_url") or "").strip(),
    })


@app.route("/api/config/dingtalk", methods=["PUT"])
def api_config_dingtalk_put():
    """保存钉钉通道配置（不含共用时段/间隔/次数）"""
    try:
        data = request.get_json() or {}
        config = load_config()
        if "dingtalk" not in config or not isinstance(config["dingtalk"], dict):
            config["dingtalk"] = {}
        dd = config["dingtalk"]
        dd["webhook_url"] = (data.get("webhook_url") or "").strip()
        dd["secret"] = (data.get("secret") or "").strip()
        dd["enabled"] = bool(data.get("enabled"))
        dd["at_all"] = bool(data.get("at_all"))
        dd["report_view_base_url"] = (data.get("report_view_base_url") or "").strip()
        raw = data.get("at_mobiles") or data.get("at_mobiles_str") or ""
        if isinstance(raw, list):
            dd["at_mobiles"] = [str(x).strip() for x in raw if str(x).strip()]
        else:
            dd["at_mobiles"] = [x.strip() for x in str(raw).replace("，", ",").split(",") if x.strip()]
        # 清理通道内重复的调度字段（统一由 schedule 管理）
        for k in ("start_hour", "end_hour", "alert_interval_hours", "max_alerts_per_day"):
            dd.pop(k, None)
        _save_config(config)
        _stop_scheduler()
        _start_scheduler()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


def _schedule_hours_from_config(sch):
    """从 schedule 配置解析巡检时段与间隔（兼容旧 morning_time / evening_time）。"""
    start_h = sch.get("start_hour")
    end_h = sch.get("end_hour")
    if start_h is None and sch.get("morning_time"):
        mt = _parse_schedule_time(sch.get("morning_time"))
        if mt:
            start_h = mt[0]
    if end_h is None and sch.get("evening_time"):
        et = _parse_schedule_time(sch.get("evening_time"))
        if et:
            end_h = et[0]
    start_h = int(start_h if start_h is not None else 9)
    end_h = int(end_h if end_h is not None else 20)
    interval = max(1, int(sch.get("interval_hours", 1) or 1))
    return start_h, end_h, interval


def _normalize_fixed_times_list(val):
    """规范化定点时刻列表，默认 ['10:00']。"""
    items = []
    if isinstance(val, list):
        raw = val
    elif isinstance(val, str):
        raw = [x.strip() for x in val.replace("，", ",").split(",") if x.strip()]
    else:
        raw = []
    for s in raw:
        p = _parse_schedule_time(str(s).strip())
        if p:
            items.append(f"{p[0]:02d}:{p[1]:02d}")
    # 去重保序
    seen = set()
    out = []
    for t in items:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out or ["10:00"]


def _parse_fixed_times_hm(val):
    """解析定点为 [(hour, minute), ...]。"""
    out = []
    for s in _normalize_fixed_times_list(val):
        p = _parse_schedule_time(s)
        if p:
            out.append(p)
    return out or [(10, 0)]


@app.route("/api/config/schedule", methods=["GET"])
def api_config_schedule_get():
    """获取统一定时调度配置（时段、间隔开关、定点、共用次数、报告推送）"""
    config = load_config()
    sch = config.get("schedule") or {}
    pr = config.get("patrol_report") or {}
    start_h, end_h, interval = _schedule_hours_from_config(sch)
    max_push = sch.get("max_pushes_per_day")
    if max_push is None:
        max_push = 10
    (win_start, win_end), win_on = _daily_random_window_cfg(sch)
    return jsonify({
        "enabled": sch.get("enabled", True) if sch.get("enabled") is not False else False,
        "start_hour": start_h,
        "end_hour": end_h,
        "interval_enabled": bool(sch.get("interval_enabled", False)),
        "interval_hours": interval,
        "interval_minutes": int(sch.get("interval_minutes") or 0),
        "fixed_times": _normalize_fixed_times_list(sch.get("fixed_times")),
        "fixed_times_str": ",".join(_normalize_fixed_times_list(sch.get("fixed_times"))),
        "export_local_report": bool(sch.get("export_local_report", False)),
        "report_output_dir": (sch.get("report_output_dir") or "report").strip() or "report",
        "max_pushes_per_day": int(max_push or 0),
        "push_enabled": bool(pr.get("enabled", False)),
        "receiver_url": pr.get("receiver_url") or "",
        "only_on_abnormal": bool(pr.get("only_on_abnormal", True)),
        "daily_random_window_enabled": win_on,
        "daily_random_window_start": "%02d:%02d" % (win_start // 60, win_start % 60),
        "daily_random_window_end": "%02d:%02d" % (win_end // 60, win_end % 60),
        "shared_push_count_today": _shared_push_daily_get(),
    })


@app.route("/api/config/schedule", methods=["PUT"])
def api_config_schedule_put():
    """保存统一调度与报告推送配置并立即生效"""
    try:
        data = request.get_json() or {}
        config = load_config()
        if "schedule" not in config or not isinstance(config["schedule"], dict):
            config["schedule"] = {}
        sch = config["schedule"]
        sch["enabled"] = data.get("enabled", True) if data.get("enabled") is not False else False
        sch["start_hour"] = max(0, min(23, int(data.get("start_hour", 9) or 9)))
        sch["end_hour"] = max(0, min(23, int(data.get("end_hour", 20) or 20)))
        sch["interval_enabled"] = bool(data.get("interval_enabled", False))
        sch["interval_hours"] = max(1, int(data.get("interval_hours", 1) or 1))
        if "daily_random_window_enabled" in data:
            sch["daily_random_window_enabled"] = bool(data.get("daily_random_window_enabled"))
        for key, dflt in (("daily_random_window_start", "08:00"), ("daily_random_window_end", "08:15")):
            if key in data:
                val = str(data.get(key) or "").strip()
                try:
                    hh, mm = val.split(":")[:2]
                    val = "%02d:%02d" % (max(0, min(23, int(hh))), max(0, min(59, int(mm))))
                except Exception:
                    val = dflt
                sch[key] = val
        im = data.get("interval_minutes")
        if im is not None:
            sch["interval_minutes"] = max(0, int(im or 0))
        ft = data.get("fixed_times")
        if ft is None:
            ft = data.get("fixed_times_str")
        sch["fixed_times"] = _normalize_fixed_times_list(ft)
        sch["export_local_report"] = bool(data.get("export_local_report", False))
        sch["report_output_dir"] = (data.get("report_output_dir") or "report").strip() or "report"
        sch["max_pushes_per_day"] = max(0, int(data.get("max_pushes_per_day", 10) or 0))

        pr = config.setdefault("patrol_report", {})
        pr["enabled"] = bool(data.get("push_enabled", False))
        pr["receiver_url"] = (data.get("receiver_url") or "").strip()
        pr["only_on_abnormal"] = bool(data.get("only_on_abnormal", True))
        pr.pop("schedule", None)
        pr.pop("source_system", None)
        pr.pop("payload_extra", None)
        _save_config(config)
        _stop_scheduler()
        _start_scheduler()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/alert_webhook", methods=["GET"])
def api_config_alert_webhook_get():
    """获取告警平台 JSON Webhook 配置（时段等读自 schedule）"""
    config = load_config()
    aw = config.get("alert_webhook") or {}
    sch = config.get("schedule") or {}
    start_h, end_h, interval = _schedule_hours_from_config(sch)
    return jsonify({
        "enabled": bool(aw.get("enabled")),
        "url": aw.get("url", "") or "",
        "alert_type": (aw.get("alert_type") or "SYSTEM_INSPECTION").strip(),
        "title": (aw.get("title") or "巡检异常告警").strip(),
        "headers": aw.get("headers") if isinstance(aw.get("headers"), dict) else {},
        "payload_extra": aw.get("payload_extra") if isinstance(aw.get("payload_extra"), dict) else {},
        "payload_template": aw.get("payload_template", "") if isinstance(aw.get("payload_template"), str) else "",
        "follow_dingtalk_schedule": True,
        "start_hour": start_h,
        "end_hour": end_h,
        "max_alerts_per_day": int(sch.get("max_pushes_per_day", 10) or 0),
        "alert_interval_hours": interval,
        "interval_enabled": bool(sch.get("interval_enabled", False)),
        "fixed_times": _normalize_fixed_times_list(sch.get("fixed_times")),
    })


@app.route("/api/config/alert_webhook", methods=["PUT"])
def api_config_alert_webhook_put():
    """保存 JSON 告警通道配置（不含共用时段/间隔/次数）"""
    try:
        data = request.get_json() or {}
        config = load_config()
        if "alert_webhook" not in config or not isinstance(config["alert_webhook"], dict):
            config["alert_webhook"] = {}
        aw = config["alert_webhook"]
        aw["enabled"] = bool(data.get("enabled"))
        aw["url"] = (data.get("url") or "").strip()
        aw["alert_type"] = (data.get("alert_type") or "SYSTEM_INSPECTION").strip()
        aw["title"] = (data.get("title") or "巡检异常告警").strip()
        h = data.get("headers")
        aw["headers"] = h if isinstance(h, dict) else {}
        pe = data.get("payload_extra")
        aw["payload_extra"] = pe if isinstance(pe, dict) else {}
        pt = data.get("payload_template")
        aw["payload_template"] = pt if isinstance(pt, str) else ""
        for k in ("follow_dingtalk_schedule", "start_hour", "end_hour", "max_alerts_per_day", "alert_interval_hours"):
            aw.pop(k, None)
        _save_config(config)
        _stop_scheduler()
        _start_scheduler()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/config/patrol_report", methods=["GET"])
def api_config_patrol_report_get():
    config = load_config()
    pr = config.get("patrol_report") or {}
    aw_extra = (config.get("alert_webhook") or {}).get("payload_extra") or {}
    return jsonify({
        "enabled": bool(pr.get("enabled", False)),
        "receiver_url": pr.get("receiver_url") or "",
        "source_system": (config.get("dashboard_title") or "运维巡检仪表盘").strip(),
        "opsProjectCode": aw_extra.get("opsProjectCode") or "",
        "only_on_abnormal": bool(pr.get("only_on_abnormal", True)),
        "schedule": pr.get("schedule") if isinstance(pr.get("schedule"), dict) else {},
    })


@app.route("/api/config/patrol_report", methods=["PUT"])
def api_config_patrol_report_put():
    try:
        data = request.get_json() or {}
        config = load_config()
        pr = config.setdefault("patrol_report", {})
        pr["enabled"] = bool(data.get("enabled", False))
        pr["receiver_url"] = (data.get("receiver_url") or "").strip()
        if "receiver_api_key" in data:
            pr["receiver_api_key"] = (data.get("receiver_api_key") or "").strip()
        pr.pop("source_system", None)
        pr.pop("payload_extra", None)
        pr["only_on_abnormal"] = bool(data.get("only_on_abnormal", True))
        sch = data.get("schedule")
        pr["schedule"] = sch if isinstance(sch, dict) else {}
        sec = data.get("security") if isinstance(data.get("security"), dict) else {}
        if sec:
            pr.setdefault("security", {})
            if "hmac_secret" in sec:
                pr["security"]["hmac_secret"] = (sec.get("hmac_secret") or "").strip()
            if "admin_token" in sec:
                pr["security"]["admin_token"] = (sec.get("admin_token") or "").strip()
            if "verify_ssl" in sec:
                pr["security"]["verify_ssl"] = bool(sec.get("verify_ssl", True))
        _save_config(config)
        _stop_scheduler()
        _start_scheduler()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/patrol/report/status", methods=["GET"])
def api_patrol_report_status():
    return jsonify(prp.get_status())


@app.route("/api/patrol/report/run", methods=["POST"])
def api_patrol_report_run():
    token = request.headers.get("X-Admin-Token") or request.args.get("admin_token") or ""
    ok, msg = prp.check_admin_token(token)
    if not ok:
        log.warning("报告推送手动触发未授权")
        return jsonify({"ok": False, "error": msg}), 401
    data = request.get_json(silent=True) or {}
    result = prp.run_push_once(
        manual=True,
        force=bool(data.get("force")),
        force_export=bool(data.get("force_export")),
        force_push=bool(data.get("force_push")),
    )
    if result.get("pushed"):
        log.info("手动报告推送成功 event_id=%s", result.get("event_id"))
    elif result.get("error"):
        log.error("手动报告推送失败: %s", result.get("error"))
    else:
        log.info("手动报告推送未执行: %s", result.get("reason") or "unknown")
    code = 200 if result.get("ok") else 500
    return jsonify(result), code


# ---------- [TEST ONLY] 告警 JSON 接收探针：本地联调用，用完请整段删除（从上一行注释到 end 标记） ----------
_TEST_ALERT_WEBHOOK_LAST = None


@app.route("/api/test/alert_webhook_receiver", methods=["GET", "POST"])
def api_test_alert_webhook_receiver():
    """POST：接收与正式告警相同的 JSON 正文并缓存；GET：查看最近一次缓存。仅用于测试。"""
    global _TEST_ALERT_WEBHOOK_LAST
    if request.method == "GET":
        if _TEST_ALERT_WEBHOOK_LAST is None:
            return jsonify({"ok": True, "message": "尚未收到 POST", "last": None})
        return jsonify({"ok": True, "last": _TEST_ALERT_WEBHOOK_LAST})
    try:
        body = request.get_json(force=True, silent=True)
        if body is None:
            raw = request.get_data() or b""
            body = raw.decode("utf-8", errors="replace") or None
    except Exception as e:
        body = {"_parse_error": str(e)}
    _TEST_ALERT_WEBHOOK_LAST = {
        "received_at": _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
        "body": body,
    }
    return jsonify({
        "ok": True,
        "received_at": _TEST_ALERT_WEBHOOK_LAST["received_at"],
        "hint": "浏览器或 curl GET 同一路径可查看完整 JSON",
    })


# ---------- [TEST ONLY] end ----------


def _summary_has_abnormal(summary):
    """是否有需要提醒的内容：异常或数据库警告均算。"""
    if not isinstance(summary, dict):
        return False
    if any((summary.get(k) or {}).get("abnormal", 0) > 0 for k in ("host", "middleware", "k8s", "database", "component")):
        return True
    if int((summary.get("database") or {}).get("warning", 0) or 0) > 0:
        return True
    return int((summary.get("k8s_cert_expiry") or {}).get("alert_count", 0) or 0) > 0


def _dispatch_channels_parallel(summary, config, *, require_abnormal=True):
    """同一份 summary 并行发送钉钉 / JSON / 报告；本轮任一路成功则共用额度只 +1。
    require_abnormal=True（间隔模式）：仅异常时发送；False（定点模式）：正常/异常都发。
    """
    dd = config.get("dingtalk") or {}
    aw = config.get("alert_webhook") or {}
    pr = config.get("patrol_report") or {}
    sch = config.get("schedule") or {}

    need_dingtalk = bool(dd.get("enabled")) and bool((dd.get("webhook_url") or "").strip())
    need_aw = bool(aw.get("enabled")) and bool((aw.get("url") or "").strip())
    need_report = bool(pr.get("enabled"))
    if not need_dingtalk and not need_aw and not need_report:
        return {
            "ok": True, "sent": False, "sent_dingtalk": False, "sent_webhook": False, "sent_report": False,
            "reason": "未启用钉钉/JSON/报告推送",
        }

    has_abnormal = _summary_has_abnormal(summary)
    if require_abnormal and not has_abnormal:
        log.info("通道发送跳过: 间隔模式且无异常")
        return {
            "ok": True, "sent": False, "sent_dingtalk": False, "sent_webhook": False, "sent_report": False,
            "reason": "无异常", "has_abnormal": False,
        }

    max_per_day = int(sch.get("max_pushes_per_day", 10) or 0)
    if max_per_day > 0 and _shared_push_daily_get() >= max_per_day:
        reason = f"今日共用推送已达上限（{max_per_day} 次）"
        log.info("通道发送跳过: %s", reason)
        return {
            "ok": True, "sent": False, "sent_dingtalk": False, "sent_webhook": False, "sent_report": False,
            "reason": reason, "has_abnormal": has_abnormal,
        }

    abn = {k: (summary.get(k) or {}).get("abnormal", 0) for k in ("host", "middleware", "k8s", "database")}
    cert_n = int((summary.get("k8s_cert_expiry") or {}).get("alert_count", 0) or 0)
    log.info(
        "并行发送通道 require_abnormal=%s has_abnormal=%s host=%s mw=%s k8s=%s db=%s cert=%s ding=%s json=%s report=%s",
        require_abnormal, has_abnormal, abn["host"], abn["middleware"], abn["k8s"], abn["database"], cert_n,
        need_dingtalk, need_aw, need_report,
    )

    project_title = (config.get("dashboard_title") or "运维巡检仪表盘").strip()
    at_mobiles = dd.get("at_mobiles")
    if not isinstance(at_mobiles, list):
        at_mobiles = [x.strip() for x in str(at_mobiles or "").replace("，", ",").split(",") if x.strip()]

    def _do_dingtalk():
        if not need_dingtalk:
            return False, None
        return _send_dingtalk_alert(
            dd.get("webhook_url", "").strip(),
            dd.get("secret", "").strip(),
            summary,
            at_all=dd.get("at_all"),
            at_mobiles=at_mobiles if not dd.get("at_all") else None,
            project_title=project_title,
            config=config,
            has_abnormal=has_abnormal,
        )

    def _do_webhook():
        if not need_aw:
            return False, None
        payload = _build_alert_webhook_payload(summary, config)
        hdr = aw.get("headers")
        if not isinstance(hdr, dict):
            hdr = {}
        return _send_alert_webhook((aw.get("url") or "").strip(), payload, hdr)

    def _do_report():
        if not need_report:
            return {"ok": True, "pushed": False, "reason": "未启用"}
        # 定点：正常也推；间隔：仅异常（上层已过滤）。跳过本模块额度自增，由本轮统一计次。
        fixed_mode = not require_abnormal
        return prp.run_push_once(
            force=True,
            force_export=fixed_mode or has_abnormal,
            force_push=fixed_mode,
            summary=summary,
            skip_quota_inc=True,
        )

    sent_dingtalk = False
    sent_webhook = False
    sent_report = False
    errors = []

    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {
            ex.submit(_do_dingtalk): "dingtalk",
            ex.submit(_do_webhook): "webhook",
            ex.submit(_do_report): "report",
        }
        for fut in as_completed(futs):
            name = futs[fut]
            try:
                result = fut.result()
            except Exception as e:
                log.exception("并行通道 %s 异常: %s", name, e)
                errors.append(f"{name}: {e}")
                continue
            if name == "dingtalk":
                ok, err = result
                if ok:
                    sent_dingtalk = True
                elif err:
                    errors.append(f"钉钉: {err}")
            elif name == "webhook":
                ok, err = result
                if ok:
                    sent_webhook = True
                elif err:
                    errors.append(f"JSON: {err}")
            elif name == "report":
                if isinstance(result, dict) and result.get("pushed"):
                    sent_report = True
                elif isinstance(result, dict) and result.get("error"):
                    errors.append(f"报告: {result.get('error')}")
                elif isinstance(result, dict) and result.get("reason") and result.get("reason") not in ("未启用",):
                    # 去重等跳过不算失败，记日志即可
                    log.info("报告通道: %s", result.get("reason"))

    any_sent = sent_dingtalk or sent_webhook or sent_report
    if any_sent:
        _shared_push_daily_inc()
        log.info(
            "本轮并行发送完成 dingtalk=%s webhook=%s report=%s quota+1",
            sent_dingtalk, sent_webhook, sent_report,
        )
        return {
            "ok": True, "sent": True,
            "sent_dingtalk": sent_dingtalk, "sent_webhook": sent_webhook, "sent_report": sent_report,
            "has_abnormal": has_abnormal, "error": "; ".join(errors) if errors else None,
        }

    reason = "；".join(errors) if errors else "未发送"
    if errors:
        log.error("本轮并行发送失败: %s", reason)
        return {
            "ok": False, "sent": False,
            "sent_dingtalk": False, "sent_webhook": False, "sent_report": False,
            "reason": reason, "error": reason, "has_abnormal": has_abnormal,
        }
    log.info("本轮并行发送: %s", reason)
    return {
        "ok": True, "sent": False,
        "sent_dingtalk": False, "sent_webhook": False, "sent_report": False,
        "reason": reason, "has_abnormal": has_abnormal,
    }


def dingtalk_notify_internal():
    """全量巡检后按调度模式并行发送钉钉/JSON/报告（供 HTTP 手动触发与兼容）。"""
    config = load_config()
    sch = config.get("schedule") or {}
    start_h, end_h, _ = _schedule_hours_from_config(sch)
    now_h = _dt.now().hour
    if not _now_in_hour_window(now_h, start_h, end_h):
        reason = f"当前不在告警时段 {start_h}:00-{end_h}:00"
        log.info("告警跳过: %s", reason)
        return {"ok": True, "sent": False, "sent_dingtalk": False, "sent_webhook": False, "sent_report": False, "reason": reason}

    report = build_export_report()
    summary = report.get("summary", {})
    _cache_last_from_report(report)
    # 间隔模式仅异常；定点模式正常/异常都发
    require_abnormal = bool(sch.get("interval_enabled", False))
    return _dispatch_channels_parallel(summary, config, require_abnormal=require_abnormal)


def _daily_random_window_cfg(schedule_cfg):
    """解析「每天随机时间窗口」配置：((start_min, end_min), enabled)。"""
    enabled = bool(schedule_cfg.get("daily_random_window_enabled", True))
    def _hm(val, dflt_h, dflt_m):
        try:
            txt = str(val or "").strip()
            if not txt:
                return dflt_h * 60 + dflt_m
            hh, mm = txt.split(":")[:2]
            return int(hh) * 60 + int(mm)
        except Exception:
            return dflt_h * 60 + dflt_m
    start = _hm(schedule_cfg.get("daily_random_window_start"), 8, 0)
    end = _hm(schedule_cfg.get("daily_random_window_end"), 8, 15)
    if end < start:
        start, end = end, start
    return (start, end), enabled


def _daily_random_state_file():
    return os.path.join("logs", "schedule_daily_state.json")


def _load_daily_random_state():
    try:
        p = _daily_random_state_file()
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def _save_daily_random_state(state):
    try:
        p = _daily_random_state_file()
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _daily_random_inspection_job():
    """每天在随机窗口（默认 08:00-08:15）内执行一次巡检，并把结果发到所有已启用通道。"""
    try:
        with app.app_context():
            config = load_config()
            sch = config.get("schedule") or {}
            if not sch.get("enabled", True):
                return
            (start_min, end_min), enabled = _daily_random_window_cfg(sch)
            if not enabled:
                return
            today = _dt.now().strftime("%Y-%m-%d")
            state = _load_daily_random_state()
            if state.get("date") != today:
                # 新的一天：随机选定窗口内的执行分钟（重启不丢、每天只发一次）
                planned = random.randint(start_min, end_min)
                state = {"date": today, "planned_minute": planned, "executed": False}
                _save_daily_random_state(state)
                log.info("每日随机巡检: 已选定今日执行时间 %02d:%02d", planned // 60, planned % 60)
            if state.get("executed"):
                return
            now_min = _dt.now().hour * 60 + _dt.now().minute
            if now_min < int(state.get("planned_minute") or start_min):
                return
            # 到点执行：先标记，避免执行过程中重启导致重复发送
            state["executed"] = True
            state["executed_at"] = _dt.now().strftime("%Y-%m-%d %H:%M:%S")
            _save_daily_random_state(state)
            log.info("每日随机巡检开始（计划 %02d:%02d，实际 %s）",
                     int(state.get("planned_minute") or 0) // 60,
                     int(state.get("planned_minute") or 0) % 60,
                     state.get("executed_at"))
            _perform_unified_inspection(config, sch, require_abnormal=False)
    except Exception:
        log.exception("每日随机巡检任务异常")


def _perform_unified_inspection(config, sch, require_abnormal=False):
    """执行一次全量巡检并按启用情况分发到各通道（钉钉 / JSON 告警 / 报告推送 / 本地报告）。"""
    parts = []
    report = build_export_report()
    summary = report.get("summary", {}) if isinstance(report, dict) else {}
    _cache_last_from_report(report)
    if sch.get("export_local_report"):
        try:
            labels = EXPORT_LABELS.get("zh", EXPORT_LABELS["zh"])
            html = render_template("report_export.html", report=report, labels=labels, lang="zh")
            out_dir = (sch.get("report_output_dir") or "report").strip() or "report"
            os.makedirs(out_dir, exist_ok=True)
            ts = _dt.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(out_dir, f"inspection_report_scheduled_{ts}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            parts.append(f"本地报告已导出 {path}")
        except Exception as e:
            log.exception("本地报告导出失败: %s", e)
            parts.append(f"导出失败: {e}")
    r = _dispatch_channels_parallel(summary, config, require_abnormal=require_abnormal)
    if r.get("sent"):
        parts.append("已发送: " + ", ".join([x for x in [
            "钉钉" if r.get("sent_dingtalk") else "",
            "JSON告警" if r.get("sent_webhook") else "",
            "报告推送" if r.get("sent_report") else "",
        ] if x]))
    else:
        parts.append("未发送: " + str(r.get("reason") or r.get("error") or ""))
    return r


def _unified_scheduled_job():
    """统一定时任务：巡检一次 → 同一份结果并行发钉钉/JSON/报告。
    定点：正常与异常都发；间隔：仅异常发送。
    """
    log.info("统一定时巡检任务开始")
    try:
        with app.app_context():
            config = load_config()
            sch = config.get("schedule") or {}
            if not sch.get("enabled", True):
                log.debug("统一任务跳过: schedule.enabled=false")
                return
            start_h, end_h, _ = _schedule_hours_from_config(sch)
            now_h = _dt.now().hour
            if not _now_in_hour_window(now_h, start_h, end_h):
                log.debug("统一任务跳过: 不在时段 %s-%s", start_h, end_h)
                return

            parts = []
            # 全量巡检一次，三通道共用同一份 summary
            require_abnormal = bool(sch.get("interval_enabled", False))
            r = _perform_unified_inspection(config, sch, require_abnormal=require_abnormal)
            if r.get("sent"):
                parts.append(
                    f"并行已发送 dingtalk={r.get('sent_dingtalk')} webhook={r.get('sent_webhook')} report={r.get('sent_report')}"
                )
            elif r.get("error"):
                parts.append(f"发送失败: {r.get('error')}")
            elif r.get("reason"):
                parts.append(f"发送: {r.get('reason')}")

            if parts:
                log.info("统一定时巡检完成: %s", "; ".join(parts))
            else:
                log.info("统一定时巡检完成: 无动作")
    except Exception as e:
        log.exception("统一定时巡检任务异常: %s", e)


def _dingtalk_cron_hours(start_h, end_h, interval_hours):
    """告警时段内 [start_h, end_h]（含），从 start_h 起每隔 interval_hours 小时一个执行点。"""
    if interval_hours <= 0:
        interval_hours = 1
    start_h = max(0, min(23, int(start_h)))
    end_h = max(0, min(23, int(end_h)))
    if start_h > end_h:
        start_h, end_h = end_h, start_h
    out = []
    h = start_h
    while h <= end_h:
        out.append(h)
        h += interval_hours
    return out


# ---------- 深度巡检（独立按钮 + 独立机器人 + 周期） ----------
DEEP_DEFAULT_CONFIG = {
    "enabled": True,
    "interval_days": 7,
    "hour": 8,
    "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=<YOUR_DINGTALK_ACCESS_TOKEN>",
    "secret": "<YOUR_DINGTALK_SECRET>",
    "at_all": False,
    "at_mobiles": [],
}


def _deep_config():
    """深度巡检配置（缺省值 + 用户配置）。"""
    cfg = load_config()
    out = dict(DEEP_DEFAULT_CONFIG)
    out.update(cfg.get("deep") or {})
    try:
        out["interval_days"] = max(1, min(365, int(out.get("interval_days") or 7)))
    except (TypeError, ValueError):
        out["interval_days"] = 7
    return out


@app.route("/api/config/deep", methods=["GET"])
def api_config_deep_get():
    return jsonify(_deep_config())


@app.route("/api/config/deep", methods=["PUT"])
def api_config_deep_put():
    try:
        data = request.get_json() or {}
        d = _deep_config()
        for key in ("webhook_url", "secret"):
            if key in data:
                d[key] = (data.get(key) or "").strip()
        if "enabled" in data:
            d["enabled"] = bool(data.get("enabled"))
        if "interval_days" in data:
            try:
                d["interval_days"] = max(1, min(365, int(data.get("interval_days") or 7)))
            except (TypeError, ValueError):
                d["interval_days"] = 7
        if "hour" in data:
            try:
                d["hour"] = max(0, min(23, int(data.get("hour") or 8)))
            except (TypeError, ValueError):
                d["hour"] = 8
        d["at_all"] = bool(data.get("at_all", d.get("at_all")))
        raw = data.get("at_mobiles") or d.get("at_mobiles") or ""
        if isinstance(raw, list):
            d["at_mobiles"] = [str(x).strip() for x in raw if str(x).strip()]
        else:
            d["at_mobiles"] = [x.strip() for x in str(raw).replace("，", ",").split(",") if x.strip()]
        cfg = load_config()
        cfg["deep"] = d
        _save_config(cfg)
        _stop_scheduler()
        _start_scheduler()
        return jsonify({"ok": True, "config": d})
    except Exception as e:
        log.warning("保存深度巡检配置失败: %s", e)
        return jsonify({"ok": False, "error": str(e)}), 500


def _to_int(v, default=0):
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return default


def _send_deep_dingtalk(deep_data, cfg=None):
    """把深度巡检结果发送到独立机器人（加签 Markdown）。"""
    dc = _deep_config()
    url = (dc.get("webhook_url") or "").strip()
    if not url:
        return False, "深度巡检机器人 webhook_url 为空", False
    try:
        import urllib.request
        ts, sign = _dingtalk_sign((dc.get("secret") or "").strip())
        sep = "&" if "?" in url else "?"
        url = "%s%stimestamp=%s&sign=%s" % (url, sep, ts, sign)
        comps = deep_data.get("components") or []
        sec = deep_data.get("security") or {}
        st = dict(sec.get("summary") or {})
        sec_total = _to_int(st.get("total"))
        sec_bad = _to_int(st.get("abnormal"))
        comp_bad = sum(1 for c in comps if c.get("status") == "异常")
        comp_warn = sum(1 for c in comps if c.get("status") == "警告")
        title = (load_config().get("dashboard_title") or "IOC 巡检").strip()
        lines = [
            "## %s · 深度巡检" % title,
            "",
            "**时间**: %s" % _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
            "",
            "| 项目 | 总数 | 异常 | 警告 |",
            "| --- | --- | --- | --- |",
            "| 组件深度巡检 | %d | %d | %d |" % (len(comps), comp_bad, comp_warn),
            "| 安全巡检 | %d | %d | %s |" % (sec_total, sec_bad, st.get("warn", "-")),
        ]
        bad_items = []
        for c in comps:
            if c.get("status") == "异常":
                bad_items.append("组件 %s：%s" % (c.get("name"), (c.get("error") or "")[:60]))
        for it in (sec.get("items") or []):
            if it.get("status") == "异常":
                bad_items.append("安全 %s：%s" % (it.get("name"), (it.get("detail") or "")[:60]))
        if bad_items:
            lines += ["", "### 异常项（前 8 条）"]
            lines += ["- " + x for x in bad_items[:8]]
        report_cfg = cfg or load_config()
        link = _dingtalk_report_link(report_cfg)
        if link:
            lines += ["", "**内网报告**: [%s](%s)" % (link, link)]
        body = {"msgtype": "markdown",
                "markdown": {"title": "%s · 深度巡检" % title, "text": "\n".join(lines)}}
        if dc.get("at_all"):
            body["at"] = {"isAtAll": True}
        elif dc.get("at_mobiles"):
            body["at"] = {"atMobiles": dc["at_mobiles"]}
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read().decode("utf-8", "replace")
        ok = '"errcode":0' in text.replace(" ", "") or '"errcode": 0' in text
        if not ok:
            return False, text[:200], False
        return True, "深度巡检报告已推送", True
    except Exception as e:
        return False, str(e)[:200], False


@app.route("/api/deep/notify", methods=["POST"])
def api_deep_notify():
    """深度巡检完成后由前端调用，推送到独立机器人。"""
    data = request.get_json(silent=True) or {}
    ok, msg, sent = _send_deep_dingtalk(data)
    if not ok and sent is False and "为空" in msg:
        return jsonify({"ok": False, "sent": False, "reason": msg})
    return jsonify({"ok": ok, "sent": sent, "reason": msg})


def _deep_scheduled_job():
    """服务端周期深度巡检：组件巡检 + 安全巡检 → 独立机器人。"""
    try:
        log.info("深度巡检定时任务开始")
        comps = collect_components()
        _cache_last("components", comps)
        with app.test_request_context("/api/security", method="POST"):
            resp = api_security_run()
            sec = resp.get_json(silent=True) or {}
        _send_deep_dingtalk({"components": comps, "security": sec})
        log.info("深度巡检定时任务完成: 组件 %d 项", len(comps))
    except Exception as e:
        log.warning("深度巡检定时任务失败: %s", e)


@app.route("/api/dingtalk/notify", methods=["POST"])
def api_dingtalk_notify():
    """巡检完成后由前端调用；若启用钉钉且在告警时段内且存在异常且未超每日上限，则发送钉钉消息"""
    r = dingtalk_notify_internal()
    if r.get("ok") is False:
        return jsonify({"ok": False, "sent": False, "error": r.get("error")}), 500
    return jsonify({"ok": True, "sent": r.get("sent", False), "reason": r.get("reason")})


@app.route("/api/config/middleware", methods=["GET"])
def api_config_middleware_list():
    return jsonify(_read_middleware_config())

@app.route("/api/config/middleware", methods=["POST"])
def api_config_middleware_add():
    try:
        data = request.get_json() or {}
        items = data.get("items", [])
        if isinstance(items, dict):
            items = [items]
        current = _read_middleware_config()
        key = lambda x: (x["ip"], x["port"])
        seen = {key(x) for x in current}
        for item in items:
            ip = (item.get("ip") or "").strip()
            port = (item.get("port") or "").strip()
            name = (item.get("name") or "").strip()
            if ip and port and key({"ip": ip, "port": port}) not in seen:
                seen.add(key({"ip": ip, "port": port}))
                current.append({"ip": ip, "port": port, "name": name,
                                "username": (item.get("username") or "").strip(),
                                "password": item.get("password") or ""})
        _write_middleware_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/middleware", methods=["PUT"])
def api_config_middleware_update():
    try:
        data = request.get_json() or {}
        old_ip = (data.get("old_ip") or data.get("ip") or "").strip()
        old_port = (data.get("old_port") or data.get("port") or "").strip()
        ip = (data.get("ip") or old_ip).strip()
        port = (data.get("port") or old_port).strip()
        name = (data.get("name") if data.get("name") is not None else "").strip()
        current = _read_middleware_config()
        for i, x in enumerate(current):
            if x["ip"] == old_ip and x["port"] == old_port:
                current[i] = {"ip": ip, "port": port, "name": name or x.get("name") or "",
                              "username": (data.get("username") or x.get("username") or "").strip(),
                              "password": (data.get("password") if data.get("password") is not None
                                           else x.get("password")) or "",
                              "service_host": (data.get("service_host") or x.get("service_host") or ""),
                              "service_port": (data.get("service_port") or x.get("service_port") or "")}
                break
        _write_middleware_config(current)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/middleware", methods=["DELETE"])
def api_config_middleware_delete():
    try:
        data = request.get_json() or {}
        to_remove = data.get("items", [])
        if not to_remove and data.get("ip") and data.get("port"):
            to_remove = [{"ip": data["ip"], "port": data["port"]}]
        if isinstance(to_remove, dict):
            to_remove = [to_remove]
        remove_set = {(x.get("ip", "").strip(), x.get("port", "").strip()) for x in to_remove}
        current = [x for x in _read_middleware_config() if (x["ip"], x["port"]) not in remove_set]
        _write_middleware_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/middleware/checklist", methods=["GET"])
def api_middleware_checklist():
    """《中间件巡检表》清单与自动化覆盖率（auto=True 表示已实现自动巡检）。"""
    try:
        import middleware_checklist as mc
        return jsonify(mc.get_checklist())
    except Exception as e:
        log.warning("中间件巡检清单读取失败: %s", e)
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/middleware/auto-credential", methods=["POST"])
def api_middleware_auto_credential():
    """自动获取中间件账号密码。

    优先从 K8S ConfigMap（如 space/common-env-middleware）按服务类型取；
    同一服务类型存在多套实例（如 REDIS_* 与 UBMP_REDIS_*）时返回候选列表，由页面让用户选择；
    ConfigMap 取不到时回退到 SSH 读取容器/进程环境变量（Elasticsearch 等）。"""
    data = request.get_json(silent=True) or {}
    ip = (data.get("ip") or "").strip()
    port = (data.get("port") or "").strip()
    name = (data.get("name") or "").strip()
    namespace = (data.get("namespace") or "space").strip() or "space"
    cm_name = (data.get("cm_name") or "common-env-middleware").strip() or "common-env-middleware"
    if not ip:
        return jsonify({"ok": False, "error": "缺少 IP"}), 400

    # 1) K8S ConfigMap（同名服务多套实例时返回候选列表供选择）
    #    注：CM 中 ES_* 与 OPENSEARCH_* 分属两套实例，端口匹配后仍多候选时需人工选择
    service = _detected_service_type(name, port)
    if service:
        cm_creds, cm_err = _k8s_cm_credentials_by_service(namespace, cm_name)
        cands = list(cm_creds.get(service) or [])
        matched = [c for c in cands if str(c.get("port") or "") == str(port)]
        if matched:
            cands = matched
        if cands:
            src = "ConfigMap %s/%s" % (namespace, cm_name)
            if len(cands) == 1:
                c = cands[0]
                return jsonify({"ok": True, "username": c.get("user") or "",
                                "password": c.get("password") or "", "source": src,
                                "instance": c.get("instance") or "", "candidates": cands,
                                "service_host": c.get("host") or "",
                                "service_port": c.get("port") or ""})
            return jsonify({"ok": True, "need_choice": True, "candidates": cands, "source": src,
                            "message": "该服务在 ConfigMap 中存在多个实例，请选择要使用的账号"})

    try:
        import paramiko
    except ImportError:
        return jsonify({"ok": False, "error": "未安装 paramiko"}), 500
    ssh_cfg = (load_config().get("ssh") or {})
    username = ssh_cfg.get("username") or "root"
    password = ssh_cfg.get("password") or ""
    ssh_port = 22
    for h in _read_hosts_config():
        if (h.get("ip") or "").strip() == ip:
            username = h.get("username") or username
            password = h.get("password") or password
            try:
                ssh_port = int(h.get("port") or 22)
            except (TypeError, ValueError):
                ssh_port = 22
            break
    script = (
        "CID=$(docker ps --format '{{.Names}}|{{.Image}}' 2>/dev/null | grep -i elastic "
        "| grep -viE 'exporter|promtail' | head -1 | cut -d'|' -f1); "
        "echo \"CID:$CID\"; "
        "if [ -n \"$CID\" ]; then "
        "docker exec $CID printenv 2>/dev/null | grep -iE '^ELASTIC_PASSWORD|^ELASTIC_PASSWORD_FILE' ; "
        "docker exec $CID sh -c \"cat /usr/share/elasticsearch/config/elasticsearch.yml 2>/dev/null\" "
        "| grep -iE 'xpack.security|ELASTIC_PASSWORD' ; fi; "
        "for p in $(pgrep -f 'org.elasticsearch.bootstrap.Elasticsearch' 2>/dev/null | head -2); do "
        "tr '\\0' '\\n' < /proc/$p/environ 2>/dev/null | grep -iE '^ELASTIC_PASSWORD'; done"
    )
    try:
        cli = paramiko.SSHClient()
        cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        cli.connect(ip, ssh_port, username, password, timeout=10,
                    look_for_keys=False, allow_agent=False)
        try:
            _, o, e = cli.exec_command(script, timeout=30)
            out = o.read().decode("utf-8", "replace")
        finally:
            cli.close()
    except Exception as ex:
        return jsonify({"ok": False, "error": "SSH 连接失败：%s" % ex}), 502
    pwd = ""
    for line in (out or "").splitlines():
        line = line.strip()
        if not line or line.startswith("CID:"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip().upper() in ("ELASTIC_PASSWORD",) and v.strip():
            pwd = v.strip().strip('"').strip("'")
            break
    note = ""
    if not pwd:
        note = "未在容器/进程环境变量中找到 ELASTIC_PASSWORD，请手工填写账号密码"
    applied = []
    if pwd and data.get("apply"):
        # 保存到匹配的中间件条目
        try:
            mw = _read_middleware_config()
            changed = False
            for m in mw:
                if m["ip"] == ip and (not port or str(m["port"]) == str(port)):
                    m["username"] = "elastic"
                    m["password"] = pwd
                    changed = True
                    applied.append("middleware %s:%s" % (m["ip"], m["port"]))
            if changed:
                _write_middleware_config(mw)
        except Exception as e:
            log.warning("中间件凭据回填失败: %s", e)
        # 保存到同主机的 ES/Nacos 组件条目（历史遗留的组件方式）
        try:
            comps = _read_components_config()
            cchanged = False
            for c in comps:
                if c.get("host") == ip and (c.get("type") or "").lower() in ("elasticsearch", "nacos"):
                    cur_user = (c.get("username") or "").strip().lower()
                    # 仅当未填账号或为占位账号（admin/elastic）时覆盖，避免误改真实账号
                    if cur_user in ("", "admin", "elastic"):
                        c["username"] = "elastic"
                        c["password"] = pwd
                        cchanged = True
                        applied.append("component %s" % c.get("name"))
            if cchanged:
                _write_components_config(comps)
        except Exception as e:
            log.warning("组件凭据回填失败: %s", e)
    return jsonify({"ok": True, "username": "elastic", "password": pwd,
                    "note": note, "applied": applied, "raw": (out or "")[:400],
                    "service_host": "", "service_port": ""})


@app.route("/api/config/databases", methods=["GET"])
def api_config_databases_list():
    return jsonify(_read_databases_config())

@app.route("/api/config/databases", methods=["POST"])
def api_config_databases_add():
    try:
        data = request.get_json() or {}
        items = data.get("items", [])
        if isinstance(items, dict):
            items = [items]
        current = _read_databases_config()
        key = lambda x: (x["host"], x["port"])
        seen = {key(x) for x in current}
        for item in items:
            host = (item.get("host") or "").strip()
            port = str(item.get("port") or "").strip()
            username = (item.get("username") or "").strip()
            password = (item.get("password") or "").strip()
            db_type = (item.get("type") or "mysql").strip()
            if host and port and key({"host": host, "port": port}) not in seen:
                seen.add(key({"host": host, "port": port}))
                current.append({"host": host, "port": port, "username": username, "password": password, "type": db_type})
        _write_databases_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/databases", methods=["PUT"])
def api_config_databases_update():
    try:
        data = request.get_json() or {}
        old_host = (data.get("old_host") or data.get("host") or "").strip()
        old_port = str(data.get("old_port") or data.get("port") or "").strip()
        host = (data.get("host") or old_host).strip()
        port = str(data.get("port") or old_port).strip()
        username = (data.get("username") or "").strip()
        password = (data.get("password") or "").strip()
        db_type = (data.get("type") or "mysql").strip()
        current = _read_databases_config()
        for i, x in enumerate(current):
            if x["host"] == old_host and x["port"] == old_port:
                current[i] = {"host": host, "port": port, "username": username, "password": password, "type": db_type}
                break
        _write_databases_config(current)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/config/databases", methods=["DELETE"])
def api_config_databases_delete():
    try:
        data = request.get_json() or {}
        to_remove = data.get("items", [])
        if not to_remove and data.get("host") is not None and data.get("port") is not None:
            to_remove = [{"host": data["host"], "port": str(data["port"])}]
        if isinstance(to_remove, dict):
            to_remove = [to_remove]
        remove_set = {(x.get("host", "").strip(), str(x.get("port", "")).strip()) for x in to_remove}
        current = [x for x in _read_databases_config() if (x["host"], x["port"]) not in remove_set]
        _write_databases_config(current)
        return jsonify({"ok": True, "count": len(current)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/favicon.ico")
def faivo():
    return 'OK'


def _export_status_display(item, labels, is_k8s=False):
    """导出时状态显示文案：按当前语言返回 正常/Normal 或 异常/Abnormal"""
    if is_k8s:
        is_ab = item.get("status") != "Running" or item.get("restarted_today", False)
    else:
        is_ab = item.get("status") != "正常"
    return labels["abnormal"] if is_ab else labels["normal"]


@app.route("/api/report/push5003", methods=["POST"])
def api_report_push5003():
    """把普通/深度/安全三类报告及完整报告上传到 5003 测试服务。

    普通巡检报告仍按原逻辑发送 5002，本接口只负责 5003 的报告中心。
    """
    try:
        import html as _html
        import urllib.request
        ts = _dt.now().strftime("%Y%m%d_%H%M%S")
        base = "http://<RECEIVER_HOST>:<DEEP_REPORT_PORT>"

        def _upload(kind, body_html):
            payload = json.dumps({"kind": kind,
                                  "filename": "inspection_%s_%s.html" % (ts, kind),
                                  "html": body_html}).encode("utf-8")
            req = urllib.request.Request(base + "/api/report/upload", data=payload,
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))

        results = {}
        # 5003 只部署深度巡检与安全巡检报告；普通巡检报告仍在 5002（基线方式）
        # 1) 深度巡检报告（组件深度巡检结果）
        comps = _LAST_INSPECTION.get("components") or []
        rows = []
        for c in comps:
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                _html.escape(str(c.get("name") or "")), _html.escape(str(c.get("type") or "")),
                _html.escape(str(c.get("status") or "")),
                _html.escape(str(c.get("error") or "")[:160])))
        deep_html = ("<!doctype html><html><head><meta charset='utf-8'><title>深度巡检报告</title></head>"
                     "<body><h1>深度巡检报告（组件深度巡检）</h1><p>生成时间：%s</p>"
                     "<table border='1' cellpadding='6'><tr><th>组件</th><th>类型</th><th>状态</th><th>说明</th></tr>%s"
                     "</table></body></html>" % (_dt.now().strftime("%Y-%m-%d %H:%M:%S"), "".join(rows)))
        results["deep"] = _upload("deep", deep_html)

        # 3) 安全巡检报告
        sec = _LAST_INSPECTION.get("security") or {}
        srows = []
        for it in (sec.get("items") or [])[:500]:
            srows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                _html.escape(str(it.get("asset") or it.get("group") or "")),
                _html.escape(str(it.get("name") or "")),
                _html.escape(str(it.get("status") or "")),
                _html.escape(str(it.get("detail") or "")[:160])))
        sec_html = ("<!doctype html><html><head><meta charset='utf-8'><title>安全巡检报告</title></head>"
                    "<body><h1>安全巡检报告</h1><p>生成时间：%s</p>"
                    "<table border='1' cellpadding='6'><tr><th>资产</th><th>巡检项</th><th>状态</th><th>说明</th></tr>%s"
                    "</table></body></html>" % (_dt.now().strftime("%Y-%m-%d %H:%M:%S"), "".join(srows)))
        results["security"] = _upload("security", sec_html)

        # 4) 完整报告（深度 + 安全合并入口）
        links = []
        for kind, label in (("deep", "深度巡检"), ("security", "安全巡检")):
            url = (results.get(kind) or {}).get("url") or ""
            if url:
                links.append('<li><a href="%s">%s →</a></li>' % (url, label))
        combined = ("<!doctype html><html><head><meta charset='utf-8'><title>完整巡检报告</title></head>"
                    "<body><h1>完整巡检报告（深度 + 安全）</h1><p>生成时间：%s</p>"
                    "<ul>%s</ul><p>可点击分项报告查看明细；普通巡检报告仍在 5002。</p></body></html>"
                    % (_dt.now().strftime("%Y-%m-%d %H:%M:%S"), "".join(links)))
        results["combined"] = _upload("combined", combined)
        return jsonify({"ok": True, "results": results})
    except Exception as e:
        log.warning("推送 5003 报告失败: %s", e)
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/export/report")
def api_export_report():
    """导出巡检清单：format=html 或 format=xlsx，lang=zh 或 en，包含异常详情"""
    fmt = (request.args.get("format") or "html").strip().lower()
    if fmt not in ("html", "xlsx"):
        return jsonify({"error": "format 须为 html 或 xlsx"}), 400
    lang = (request.args.get("lang") or "zh").strip().lower()
    if lang != "en":
        lang = "zh"
    labels = EXPORT_LABELS.get(lang, EXPORT_LABELS["zh"])
    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report = build_export_report()
    if fmt == "html":
        html = render_template("report_export.html", report=report, labels=labels, lang=lang)
        return Response(html, mimetype="text/html; charset=utf-8",
                       headers={"Content-Disposition": f"attachment; filename=inspection_report_{ts}.html"})
    if fmt == "xlsx":
        try:
            from openpyxl import Workbook
            from io import BytesIO
        except ImportError:
            return jsonify({"error": "未安装 openpyxl，无法导出 Excel。请运行: pip install openpyxl"}), 503
        wb = Workbook()
        ws0 = wb.active
        ws0.title = labels["overview"]
        ws0.append([labels["report_title"], ""])
        ws0.append([labels["generated_at"], report["generated_at"]])
        ws0.append([])
        s = report["summary"]
        ws0.append([labels["type"], labels["total"], labels["normal"], labels["abnormal"]])
        for key, key_label in [("host", "host"), ("middleware", "middleware"), ("k8s", "k8s"), ("database", "database")]:
            ws0.append([labels[key_label], s[key]["total"], s[key]["normal"], s[key]["abnormal"]])
        ws1 = wb.create_sheet(labels["host"])
        ws1.append([labels["ip"], labels["name"], "CPU%", "Memory%", "Disk%", labels["status"], labels["abnormal_note"]])
        for h in report["hosts"]:
            row = [h.get("ip", ""), h.get("name", ""), h.get("cpu", ""), h.get("memory", ""), h.get("disk", ""), _export_status_display(h, labels)]
            det = h.get("abnormal_detail")
            row.append(_host_abnormal_note_for_export(det))
            ws1.append(row)
        ws2 = wb.create_sheet(labels["middleware"])
        ws2.append([labels["ip"], labels["port"], labels["name"], labels["status"]])
        for m in report["middleware"]:
            ws2.append([m.get("ip", ""), m.get("port", ""), m.get("name", ""), _export_status_display(m, labels)])
        ws3 = wb.create_sheet("K8S")
        ws3.append([labels["cluster"], labels["namespace"], labels["pod"], labels["status"], labels["restarts"], labels["abnormal_note_k8s"]])
        for p in report["k8s"]:
            det = p.get("abnormal_detail")
            if isinstance(det, dict):
                parts = []
                for c in det.get("containers", []):
                    line = c.get("abnormal_display") or _k8s_container_abnormal_text(c, labels.get("container", "容器"))
                    if line:
                        parts.append(line)
                for e in det.get("events", [])[:10]:
                    parts.append(f"[{e.get('type')}] {e.get('reason')}: {e.get('message')}")
                abnormal_text = "\n".join(parts)
            else:
                abnormal_text = ""
            ws3.append([p.get("cluster", ""), p.get("namespace", ""), p.get("name", ""), _export_status_display(p, labels, is_k8s=True), p.get("restart_count", ""), abnormal_text])
        ws4 = wb.create_sheet(labels["database"])
        ws4.append([labels["host_col"], labels["port"], labels["type"], labels["status"], labels["abnormal_note"]])
        for db in report["databases"]:
            det = db.get("abnormal_detail")
            row = [db.get("host", ""), db.get("port", ""), db.get("type", ""), _export_status_display(db, labels)]
            notes = []
            if isinstance(det, dict):
                notes.extend(a.get("message", "") for a in (det.get("alerts") or []))
            deep = db.get("deep_items") or []
            if deep:
                notes.append("；".join(f"{x.get('name')}[{x.get('status')}]" for x in deep))
            row.append("\n".join(notes) if notes else "")
            ws4.append(row)
        if report.get("components"):
            ws5 = wb.create_sheet(labels["component"])
            ws5.append([labels["name"], labels["comp_type"], labels["ip"], labels["port"], labels["status"],
                        labels["comp_item"], labels["item_status"], labels["comp_detail"]])
            for c in report["components"]:
                cst = _export_status_display({"status": c.get("status")}, labels)
                its = c.get("items") or []
                err = c.get("error") or ""
                if not its and err:
                    ws5.append([c.get("name", ""), c.get("type", ""), c.get("host", ""), c.get("port", ""),
                                cst, "-", "-", err])
                for it in its:
                    ws5.append([c.get("name", ""), c.get("type", ""), c.get("host", ""), c.get("port", ""),
                                cst, it.get("name", ""), it.get("status", ""), it.get("detail", "")])
        if report.get("k8s_cluster"):
            ws6 = wb.create_sheet("K8S-" + labels.get("cluster", "集群"))
            ws6.append([labels["cluster"], labels["status"], labels["error"] if labels.get("error") else "错误",
                        labels["nodes_ready"], labels["restarts"], labels["workloads_not_ready"], labels["abnormal_note"]])
            for cl in report["k8s_cluster"]:
                nodes = cl.get("nodes") or {}
                wl = cl.get("workloads") or {}
                note = "; ".join(
                    f"{n.get('name')}({n.get('ready') and 'Ready' or 'NotReady'})"
                    for n in (nodes.get("items") or []) if not n.get("ready")
                ) + "; ".join(
                    f"{w.get('kind')}/{w.get('namespace')}/{w.get('name')} {w.get('ready')}/{w.get('desired')}"
                    for w in (wl.get("items") or [])
                )
                ws6.append([cl.get("cluster", ""), _export_status_display({"status": cl.get("status")}, labels),
                            cl.get("error") or "",
                            f"{nodes.get('ready', 0)}/{nodes.get('total', 0)}" if nodes else "-",
                            "-", wl.get("not_ready", 0) if wl else "-", note.strip()])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return Response(buf.getvalue(), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       headers={"Content-Disposition": f"attachment; filename=inspection_report_{ts}.xlsx"})


# ---------- 定时巡检并导出 HTML ----------
def _parse_schedule_time(s):
    """解析 'HH:MM' 为 (hour, minute)，无效返回 None"""
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    if not s:
        return None
    parts = s.split(":")
    if len(parts) != 2:
        return None
    try:
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return (h, m)
    except ValueError:
        pass
    return None


def save_report_html(kind):
    """执行全量巡检并导出 HTML 到配置的 report_output_dir。kind 为 'morning' 或 'evening'。"""
    with app.app_context():
        try:
            report = build_export_report()
            labels = EXPORT_LABELS.get("zh", EXPORT_LABELS["zh"])
            html = render_template("report_export.html", report=report, labels=labels, lang="zh")
            config = load_config()
            out_dir = (config.get("schedule") or {}).get("report_output_dir") or "report"
            os.makedirs(out_dir, exist_ok=True)
            ts = _dt.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(out_dir, f"inspection_report_{kind}_{ts}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            log.info("本地报告已导出 kind=%s path=%s", kind, path)
        except Exception as e:
            log.exception("本地报告导出失败 kind=%s: %s", kind, e)


_scheduler = None


def _stop_scheduler():
    """停止定时巡检调度器（保存配置后重新启动时调用）。"""
    global _scheduler
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
            log.info("调度器已停止")
        except Exception as e:
            log.warning("调度器停止异常: %s", e)
        _scheduler = None


def _start_scheduler():
    """根据 config 启动统一调度：定点或时段内间隔；一次任务覆盖钉钉/JSON/报告。"""
    global _scheduler
    if not HAS_APSCHEDULER or CronTrigger is None:
        log.warning("未安装 APScheduler，定时任务不可用")
        return
    if _scheduler is not None:
        return
    config = load_config()
    schedule_cfg = config.get("schedule") or {}
    dd = config.get("dingtalk") or {}
    aw = config.get("alert_webhook") or {}
    jobs_added = 0

    _scheduler = BackgroundScheduler()

    sch_on = bool(schedule_cfg.get("enabled", True))
    export_on = bool(schedule_cfg.get("export_local_report"))
    push_on = bool((config.get("patrol_report") or {}).get("enabled"))
    dd_on = bool(dd.get("enabled")) and bool((dd.get("webhook_url") or "").strip())
    aw_on = bool(aw.get("enabled")) and bool((aw.get("url") or "").strip())

    if sch_on and (export_on or push_on or dd_on or aw_on):
        start_h, end_h, interval = _schedule_hours_from_config(schedule_cfg)
        interval_on = bool(schedule_cfg.get("interval_enabled", False))
        if interval_on:
            hours = _dingtalk_cron_hours(start_h, end_h, interval)
            if hours:
                hour_str = ",".join(str(h) for h in hours)
                _scheduler.add_job(
                    _unified_scheduled_job,
                    CronTrigger(hour=hour_str, minute="0", second="0"),
                    id="unified_inspection",
                    replace_existing=True,
                )
                log.info(
                    "调度: 统一巡检(间隔) %s-%s点 每%s小时 hours=%s export=%s push=%s ding=%s json=%s",
                    start_h, end_h, interval, hour_str, export_on, push_on, dd_on, aw_on,
                )
                jobs_added += 1
        else:
            for i, (hh, mm) in enumerate(_parse_fixed_times_hm(schedule_cfg.get("fixed_times"))):
                _scheduler.add_job(
                    _unified_scheduled_job,
                    CronTrigger(hour=hh, minute=mm, second="0"),
                    id=f"unified_inspection_fixed_{i}",
                    replace_existing=True,
                )
                jobs_added += 1
            times_str = ",".join(_normalize_fixed_times_list(schedule_cfg.get("fixed_times")))
            log.info(
                "调度: 统一巡检(定点) times=%s 时段校验=%s-%s export=%s push=%s ding=%s json=%s",
                times_str, start_h, end_h, export_on, push_on, dd_on, aw_on,
            )

    # 每日随机窗口巡检（默认 08:00-08:15 随机时刻执行一次，结果发往所有已启用通道）
    (win_start, win_end), win_on = _daily_random_window_cfg(schedule_cfg)
    if sch_on and win_on and (export_on or push_on or dd_on or aw_on):
        _scheduler.add_job(
            _daily_random_inspection_job,
            CronTrigger(minute="*", second="0"),
            id="daily_random_inspection",
            replace_existing=True,
        )
        jobs_added += 1
        log.info("调度: 每日随机巡检窗口 %02d:%02d-%02d:%02d（每天随机一个时刻，正常与异常都发）",
                 win_start // 60, win_start % 60, win_end // 60, win_end % 60)

    # 深度巡检周期任务（默认每 7 天，独立机器人推送）
    deep_cfg = _deep_config()
    if deep_cfg.get("enabled") and (deep_cfg.get("webhook_url") or "").strip():
        from apscheduler.triggers.interval import IntervalTrigger
        days = int(deep_cfg.get("interval_days") or 7)
        try:
            hour = int(deep_cfg.get("hour") or 8)
        except (TypeError, ValueError):
            hour = 8
        if days == 7:
            _scheduler.add_job(_deep_scheduled_job,
                               CronTrigger(day_of_week="mon", hour=hour, minute=0, second=0),
                               id="deep_inspection", replace_existing=True)
        else:
            _scheduler.add_job(_deep_scheduled_job, IntervalTrigger(days=days),
                               id="deep_inspection", replace_existing=True)
        jobs_added += 1
        log.info("调度: 深度巡检 每 %s 天（%02d:00）→ 独立机器人", days, hour)

    if jobs_added == 0:
        _scheduler = None
        log.warning("调度器未启动: 未配置任何定时任务")
        return

    _scheduler.start()
    log.info("调度器已启动 jobs=%s", jobs_added)


def _host_abnormal_note_for_export(det):
    """导出报告用：主机异常说明（连接失败 / 阈值超限等）。"""
    if not isinstance(det, dict):
        return ""
    parts = [str(a.get("message", "")).strip() for a in (det.get("alerts") or []) if a.get("message")]
    if parts:
        return "\n".join(parts)
    return (det.get("error") or "").strip()


def get_host_detail_data(ip):
    """获取主机详情数据（含异常告警），供 API 与导出共用。失败返回 None 或含 error 的 dict。"""
    try:
        config = load_config()
        ssh_config = config.get("ssh", {})
        for h in _read_hosts_config():
            if (h.get("ip") or "").strip() == (ip or "").strip():
                port = h.get("port", "22") or "22"
                try:
                    port = int(port)
                except (TypeError, ValueError):
                    port = 22
                ssh_config = {**ssh_config, "port": port, "username": h.get("username") or ssh_config.get("username", "root"), "password": h.get("password") or ssh_config.get("password", "")}
                break
        thresholds = config.get("thresholds", {})
        # 详情复用「最近一次巡检」的结果，保证与列表数值/状态完全一致（不再重复巡检）
        host_info = None
        try:
            for item in (_LAST_INSPECTION.get("hosts") or []):
                if isinstance(item, dict) and str(item.get("ip") or "").strip() == (ip or "").strip():
                    host_info = item
                    break
        except Exception:
            host_info = None
        from_cache = host_info is not None
        if not host_info:
            host_info = collect_single_host(ip, thresholds, ssh_config, use_local_fallback=False)
        if not host_info:
            return None
        detail_info = {
            "ip": ip,
            "cpu": host_info.get("cpu", 0),
            "memory": host_info.get("memory", 0),
            "disk": host_info.get("disk", 0),
            "disks": host_info.get("disks", []),
            "status": host_info.get("status", "异常"),
            "alerts": _host_build_threshold_alerts(
                host_info.get("cpu", 0),
                host_info.get("memory", 0),
                host_info.get("disk", 0),
                host_info.get("disks", []),
                thresholds,
            ),
            "login_info": [],
            "system_info": {},
            "backup": _host_backup_summary(_load_backup_status().get(ip)),
            "growth_alerts": host_info.get("growth_alerts") or [],
            "from_last_inspection": from_cache,
        }
        conn_err = (host_info.get("error") or "").strip()
        if conn_err:
            detail_info["alerts"].insert(0, {
                "type": "connection",
                "level": "error",
                "message": conn_err,
            })
        # 资源增长异常（较上一次巡检）也作为告警展示，说明为何判为异常
        for g in (host_info.get("growth_alerts") or []):
            detail_info["alerts"].insert(0, {
                "type": "resource_growth",
                "level": "warning",
                "message": g,
            })
        username = ssh_config.get("username", "root")
        port = ssh_config.get("port", 22)
        timeout = ssh_config.get("timeout", 5)
        password = ssh_config.get("password", "")
        key_file = ssh_config.get("key_file", "")
        if HAS_PARAMIKO:
            try:
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                if key_file and os.path.exists(key_file):
                    ssh.connect(hostname=ip, port=port, username=username,
                              key_filename=key_file, timeout=timeout,
                              look_for_keys=False, allow_agent=False)
                elif password:
                    ssh.connect(hostname=ip, port=port, username=username,
                              password=password, timeout=timeout,
                              look_for_keys=False, allow_agent=False)
                else:
                    ssh.connect(hostname=ip, port=port, username=username, timeout=timeout)
                stdin, stdout, stderr = ssh.exec_command("uname -a", timeout=5)
                if stdout:
                    detail_info["system_info"]["os"] = stdout.read().decode('utf-8').strip()
                stdin, stdout, stderr = ssh.exec_command("last -n 10", timeout=5)
                if stdout:
                    login_output = stdout.read().decode('utf-8').strip()
                    detail_info["login_info"] = login_output.split('\n')[:10]
                stdin, stdout, stderr = ssh.exec_command("uptime", timeout=5)
                if stdout:
                    detail_info["system_info"]["uptime"] = stdout.read().decode('utf-8').strip()
                ssh.close()
            except Exception as e:
                err_msg = _host_format_ssh_exception(e)
                detail_info["error"] = err_msg
                if not conn_err:
                    detail_info["alerts"].insert(0, {
                        "type": "connection",
                        "level": "error",
                        "message": err_msg,
                    })
        return detail_info
    except Exception:
        return None


@app.route("/api/host/<ip>/detail")
def api_host_detail(ip):
    """获取主机详细信息"""
    data = get_host_detail_data(ip)
    if data is None:
        return jsonify({"error": "主机不存在或无法连接"}), 404
    return jsonify(data)


prp.init_patrol_report(
    load_config,
    get_summary_data,
    build_report_export_bytes,
    _collect_lists_for_dedup,
    app,
    _patrol_push_lock,
)

def _migrate_db_like_middleware_to_databases():
    """把中间件清单里的 MySQL / Cassandra 等归入数据库配置（不再作为中间件巡检）。"""
    try:
        # 直接读原始 middleware.txt，避免过滤后的列表看不到待迁移条目
        raw = []
        for line in _read_lines_any_encoding("middleware.txt"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(":")
            if len(parts) < 2:
                continue
            ip, port = parts[0].strip(), parts[1].strip()
            name = parts[2].strip() if len(parts) >= 3 else ""
            raw.append({"ip": ip, "port": port, "name": name})
        dbs = _read_databases_config()
        db_seen = {(str(d.get("host")), str(d.get("port"))) for d in dbs}
        moved = []
        keep = []
        for m in raw:
            stype = _db_like_type(m.get("name"), m.get("port"))
            if not stype:
                keep.append(m)
                continue
            key = (str(m.get("ip")), str(m.get("port")))
            if key not in db_seen:
                db_seen.add(key)
                cred = ((load_config().get("middleware_credentials") or {})
                        .get("%s:%s" % (m.get("ip"), m.get("port"))) or {})
                dbs.append({"host": m.get("ip"), "port": str(m.get("port")),
                            "username": cred.get("username") or "",
                            "password": cred.get("password") or "", "type": stype})
                moved.append("%s:%s -> %s" % (m.get("ip"), m.get("port"), stype))
        # 同一主机同一类型只保留一条（优先主端口），避免 33060/7000/9160 等内部端口重复入库
        primary = {"mysql": 3306, "postgresql": 5432, "cassandra": 9042, "redis": 6379}
        groups = {}
        for d in dbs:
            groups.setdefault((str(d.get("host")), (d.get("type") or "").lower()), []).append(d)
        dedup = []
        for key, items_ in groups.items():
            if len(items_) == 1:
                dedup.append(items_[0])
                continue
            prim = [x for x in items_ if int(x.get("port") or 0) == primary.get(key[1], -1)]
            dedup.append((prim or items_)[0])
        dedup.sort(key=lambda x: (str(x.get("host")), str(x.get("port"))))
        if moved or len(dedup) != len(dbs):
            _write_databases_config(dedup)
            _write_middleware_config(keep)
            log.info("已将 %d 个数据库类中间件并入数据库配置: %s", len(moved), "; ".join(moved))
    except Exception as e:
        log.warning("数据库类中间件归类失败: %s", e)


# 历史数据归类统一：数据库类组件并回数据库配置
_migrate_db_components_to_databases()
_migrate_db_like_middleware_to_databases()


if __name__ == "__main__":
    # 关闭 use_reloader，否则 Windows 等环境下子进程未带 WERKZEUG_RUN_MAIN 时定时任务不启动
    _start_scheduler()
    _debug = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    _port = int(os.environ.get("PORT", "5000") or 5000)
    app.run(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=_port,
        debug=_debug,
        use_reloader=False,
        threaded=True
    )
