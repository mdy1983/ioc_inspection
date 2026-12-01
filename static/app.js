const i18n = {
  zh: {
    title: "运维巡检仪表盘",
    subtitle: "实时监控 · 数据可视化 · 运维决策支持",

    host_total_label: "巡检主机总数",
    core_overview_title: "核心指标概览",
    host_unit: "台服务器",
    middleware_total_label: "中间件总数",
    middleware_unit: "个组件",
    k8s_total_label: "K8S服务总数",
    k8s_unit: "个服务",

    badge_all_ok: "全部正常运行",
    badge_has_abnormal: "存在异常",
    badge_no_abnormal: "无异常",
    badge_all_running: "全部运行中",
    rate_label: "正常率",

    btn_lang_zh: "中文",
    btn_lang_en: "EN",
    btn_hosts: "主机",
    btn_middleware: "中间件",
    btn_k8s: "K8S",
    btn_database: "数据库",
    database_total_label: "数据库总数",
    database_unit: "个数据库",

    th_host_ip: "IP",
    th_host_name: "名称",
    th_host_cpu: "CPU%",
    th_host_mem: "内存%",
    th_host_disk: "磁盘%",
    th_host_status: "状态",
    loading_text: "正在巡检中...",

    th_mw_ip: "IP",
    th_mw_name: "中间件名称",
    th_mw_port: "端口",
    th_mw_status: "状态",

    th_k8s_cluster: "集群",
    th_k8s_ns: "命名空间",
    th_k8s_pod: "Pod",
    th_k8s_status: "状态",
    th_k8s_restarts: "重启次数",
    th_db_host: "主机",
    th_db_port: "端口",
    th_db_name: "数据库",
    th_db_type: "类型",
    th_db_status: "状态",
    th_db_count: "数据库数量",
    th_db_size: "数据大小(GB)",
    th_db_deep: "深度检查(锁/慢SQL/主从)",
    th_db_slow: "慢SQL",
    th_db_slow_btn: "查看",
    slowsql_title: "慢 SQL 列表",
    slowsql_loading: "加载中…（不影响巡检结果）",
    slowsql_empty: "未捕获到慢 SQL",
    slowsql_error: "获取慢 SQL 失败",
    slowsql_col_count: "次数",
    slowsql_col_total: "总耗时",
    slowsql_col_avg: "平均耗时",
    slowsql_export_html: "导出 HTML",
    slowsql_over: "超阈值",
    slowsql_threshold: "阈值",
    slowsql_over_count: "超阈值条数",
    config_threshold_slow_query: "慢 SQL 阈值 (秒)",
    config_threshold_slow_query_hint: "执行耗时超过该秒数的查询判定为慢 SQL（MySQL/PostgreSQL 按当前执行中查询统计，Redis 按 SLOWLOG）；慢 SQL 列表中的超阈值条目会被标记。",
    slowsql_export_excel: "导出 Excel",
    slowsql_load_first: "请先点击查看慢 SQL 列表",
    btn_security_inspect: "安全巡检",
    security_title: "安全类巡检结果（每日安全巡检清单）",
    security_running: "正在执行安全类巡检（主机 SSH 检查耗时较久，请稍候）…",
    security_error: "安全类巡检执行失败",
    security_more: "检查方法 / 合格标准 / 处置建议",
    security_target: "对象",
    security_method: "检查方法",
    security_criteria: "合格标准",
    security_action: "异常处置",
    security_total: "总数",
    security_abnormal: "异常",
    security_warn: "警告",
    security_normal: "正常",
    security_items: "共",
    security_filter_all: "全部",
    security_filter_bad: "只看异常",
    security_filter_warn: "异常+警告",
    security_rerun: "重新执行",
    security_empty: "当前筛选条件下没有巡检项",
    security_no_data: "暂无安全类巡检结果，点击「重新执行」开始检测",
    security_assets: "资产数",
    security_risk_all: "全部风险",
    security_risk_high: "高风险",
    security_risk_mid: "中风险",
    security_risk_low: "低风险",
    config_mw_auto_cred: "自动获取账号密码",
    config_mw_auto_cred_short: "自动获取凭据",
    config_mw_auto_cred_ok: "已获取并保存账号密码",
    config_mw_auto_cred_failed: "未能自动获取账号密码，请手工填写",
    config_mw_auto_cred_multi: "该服务在 ConfigMap 中存在多套实例，请选择账号：",
    detail_backup_title: "备份结果",
    detail_backup_status: "备份状态",
    detail_backup_detail: "备份说明",
    detail_backup_task: "备份任务",
    detail_backup_cron: "执行计划",
    detail_backup_result: "执行结果",
    detail_backup_script: "脚本",
    btn_security_tab: "安全巡检",
    config_threshold_growth: "资源增长阈值 (百分点)",
    config_threshold_growth_hint: "CPU / 内存 / 磁盘较上一次巡检上升超过该百分点数时判定为异常；0 表示关闭该项判定。",
    th_host_backup: "备份",
    backup_ok: "已备份",
    backup_bad: "备份异常",
    backup_no_task: "无备份任务",
    backup_not_probed: "未探测",
    db_detail_db_count: "数据库数量",
    db_detail_db_list: "数据库列表",
    db_detail_memory: "内存使用",
    db_detail_disk_size: "数据大小",
    db_detail_cpu: "CPU使用率",
    db_detail_memory: "内存使用率",
    db_detail_disk: "磁盘使用率",

    status_normal: "正常",
    status_warning: "警告",
    status_abnormal: "异常",

    normal: "正常",
    abnormal: "异常",

    btn_charts: "📊 统计图表",
    btn_config_manage: "⚙️ 配置管理",
    btn_table: "📋 数据表格",
    chart_host_status: "主机状态分布",
    chart_middleware_status: "中间件状态分布",
    chart_k8s_status: "K8S服务状态分布",
    chart_host_cpu: "主机CPU使用率",
    chart_host_memory: "主机内存使用率",
    chart_host_disk: "主机磁盘使用率",
    chart_database_status: "数据库状态分布",
    chart_database_conn: "数据库连接使用率",
    chart_database_cache: "数据库缓存命中率",
    chart_overview: "整体概览",
    modal_title: "主机详情",
    detail_ip: "IP地址",
    detail_cpu: "CPU使用率",
    detail_memory: "内存使用率",
    detail_disk: "磁盘使用率",
    detail_status: "状态",
    detail_alerts: "异常告警",
    detail_login: "最近登录",
    detail_system: "系统信息",
    detail_disks_title: "磁盘巡检挂载点",
    detail_disk_mount: "挂载点",
    detail_disk_watch_state: "状态",
    detail_disk_state_no_mount: "无该路径挂载",
    detail_disk_size: "容量",
    detail_disk_used: "已用",
    detail_disk_avail: "可用",
    detail_disk_use_pct: "使用率",
    no_alerts: "无异常告警",
    no_login: "无登录记录",
    close: "关闭",
    os: "操作系统",
    uptime: "运行时间",
    load_detail_error: "加载详情失败",
    btn_export_html: "导出 HTML",
    btn_export_xlsx: "导出 Excel",
    btn_start_inspect: "开始巡检",
    btn_normal_inspect: "普通巡检",
    btn_deep_inspect: "深度巡检",
    deep_inspecting: "正在执行深度巡检（组件深度检查 + 安全巡检，耗时较久）…",
    deep_notify_ok: "深度巡检报告已推送到独立机器人",
    deep_notify_fail: "深度巡检完成，但机器人推送失败",
    config_deep_title: "深度巡检（独立周期与机器人）",
    config_deep_hint: "深度巡检包含组件深度巡检与安全巡检；默认机器人仍只发送「开始巡检」结果，深度巡检结果发到下方独立机器人。",
    config_deep_enabled: "启用周期深度巡检",
    config_deep_interval: "巡检周期（天）",
    config_deep_hour: "执行小时",
    config_deep_webhook: "深度巡检机器人 Webhook",
    config_deep_secret: "加签 Secret",
    config_deep_at_all: "@所有人",
    config_deep_at_mobiles: "@指定手机号（逗号分隔）",
    btn_stop_inspect: "停止巡检",
    status_inspecting: "巡检中...",
    status_stopped: "已停止",
    empty_table_msg: "请点击上方「开始巡检」一次拉取主机、中间件、K8S、数据库等全部数据",
    db_modal_title: "数据库详情",
    db_detail_host: "主机",
    db_detail_port: "端口",
    db_detail_name: "数据库名",
    db_detail_type: "类型",
    db_detail_conn_usage: "连接使用率",
    db_detail_slow_queries: "慢查询数",
    db_detail_cache_hit: "缓存命中率",
    db_detail_max_conn: "最大连接数",
    db_detail_curr_conn: "当前连接数",
    db_thresholds: "当前阈值",
    db_suggestions: "处理建议",
    db_threshold_max_conn: "最大连接数阈值",
    db_threshold_cache_hit: "缓存命中率阈值",
    db_threshold_conn_timeout: "连接超时",
    db_threshold_slow_query: "慢查询时间阈值",
    db_detail_redis_memory: "内存使用",
    db_detail_redis_uptime: "运行时间",
    db_detail_redis_version: "Redis版本",
    db_detail_redis_role: "角色",
    db_detail_deep_title: "深度巡检项",
    db_detail_deep_item: "巡检项",
    db_detail_deep_result: "结果",
    db_detail_deep_detail: "说明",
    db_detail_metrics_note: "指标说明",
    db_detail_metrics_note_text: "该类型无 MySQL 指标，请查看下方「深度巡检项」",
    unit_second: "秒",
    unit_day: "天",

    k8s_modal_title: "Pod 详情",
    k8s_detail_cluster: "集群",
    k8s_detail_namespace: "命名空间",
    k8s_detail_pod: "Pod",
    k8s_detail_phase: "状态",
    k8s_detail_containers: "容器状态与异常",
    k8s_detail_container_name: "容器",
    k8s_detail_restarts: "重启次数",
    k8s_detail_ready: "就绪",
    k8s_detail_state: "状态",
    k8s_detail_reason: "原因",
    k8s_detail_message: "说明",
    k8s_detail_events: "事件",
    k8s_detail_no_issues: "无异常",
    k8s_detail_last_exit: "上次退出",
    k8s_restarted_within_days: "{0}天内重启过",
    k8s_restarted_days_ago: "{0}天前重启",

    config_manage_title: "配置管理",
    config_theme_title: "主题名称",
    config_save_title: "保存",
    config_tab_hosts: "主机",
    config_tab_middleware: "中间件",
    config_tab_databases: "数据库",
    config_tab_k8s: "K8S",
    config_add: "添加",
    config_batch_add: "批量添加",
    config_delete: "删除",
    config_empty: "暂无数据",
    config_th_ip: "IP",
    config_th_user: "账号",
    config_auto_cred: "自动获取凭据",
    config_th_port: "端口",
    config_th_name: "名称",
    config_th_action: "操作",
    config_th_host_name: "名称",
    config_th_db_host: "主机",
    config_th_db_port: "端口",
    config_th_db_user: "账号",
    config_th_type: "类型",
    config_placeholder_host_ip: "IP",
    config_placeholder_host_user_opt: "账号(可选)",
    config_placeholder_host_pwd_opt: "密码(可选)",
    config_placeholder_host_name_opt: "名称(可选)",
    config_placeholder_host_batch: "批量添加，每行：IP 或 IP:端口 或 IP:端口:账号:密码:名称（端口默认22）",
    config_placeholder_mw_ip: "IP",
    config_placeholder_mw_port: "端口",
    config_placeholder_mw_name_opt: "名称(可选)",
    config_placeholder_mw_batch: "批量添加，每行一个：IP:端口 或 IP:端口:名称",
    config_placeholder_db_host: "IP",
    config_placeholder_db_port: "端口",
    config_placeholder_db_user: "账号",
    config_placeholder_db_pwd: "密码",
    config_placeholder_db_batch: "批量添加，每行一个：host:port:username:password:type",
    config_k8s_name: "名称",
    config_k8s_kubeconfig: "Kubeconfig 内容",
    config_k8s_add: "添加",
    config_k8s_set_active: "设为当前",
    config_k8s_current: "当前使用",
    config_k8s_saved: "保存成功",
    config_placeholder_k8s_name: "my-cluster",
    config_placeholder_k8s_kubeconfig: "粘贴完整 kubeconfig 内容...",
    config_k8s_watch_namespaces: "巡检命名空间（可选）",
    config_k8s_per_cluster_hint: "每个集群一行：左侧下拉可选「巡检全部」或「仅所选」；选「仅所选」后点「选择命名空间」。默认巡检全部。",
    config_k8s_restart_days: "Pod 重启告警判定天数",
    config_k8s_restart_days_hint: "只统计最近 N 天内的重启次数；留空或无效值按 3 天。范围 1–365。",
    config_k8s_restart_count: "Pod 重启次数阈值（次）",
    config_k8s_restart_count_hint: "例如填 5：只有「最近 N 天内重启次数 ≥ 5」的 Pod 才判异常，其余正常。默认 5。",
    config_k8s_cert_expiry_days: "K8S 客户端证书到期预警（天）",
    config_k8s_cert_expiry_days_hint: "kubeconfig 内客户端证书在 N 天内到期或已过期时，与钉钉/JSON 巡检告警一并推送；0 关闭。默认 7。",
    config_k8s_cert_user_scope: "证书检查范围",
    config_k8s_cert_user_scope_all: "检查所有用户（users）的客户端证书",
    config_k8s_cert_user_scope_admin: "仅检查管理员用户（用户名 admin 或 kubernetes-admin）",
    config_k8s_cert_user_scope_hint: "非 YAML 结构、无法解析用户名的证书条目在「仅管理员」模式下会被跳过。",
    config_k8s_ns_mode_all: "巡检全部命名空间",
    config_k8s_ns_mode_selected: "仅巡检下方勾选的命名空间",
    config_k8s_ns_mode_selected_short: "仅所选",
    config_k8s_pick_ns: "选择命名空间",
    config_k8s_load_ns: "从集群加载列表",
    config_k8s_ns_select_all: "全选",
    config_k8s_ns_clear: "全不选",
    config_k8s_ns_group_all: "本组全选",
    config_k8s_ns_group_none: "本组清空",
    config_k8s_ns_list_title: "命名空间列表",
    config_k8s_ns_loading: "正在加载命名空间…",
    config_k8s_ns_none: "未获取到命名空间（请检查集群与权限）",
    config_k8s_ns_need_one: "请至少勾选一个命名空间，或在下拉中改为「巡检全部」。",
    config_k8s_ns_modal_ok: "确定",
    config_k8s_ns_modal_cancel: "取消",
    config_k8s_save: "保存配置",
    config_k8s_watch_namespaces_hint: "每个集群可单独设置巡检范围；旧版全局命名空间列表仍会在首次读取时兼容。",
    config_k8s_save_watch: "保存命名空间",
    config_err_k8s_name: "请输入名称",
    config_err_k8s_kubeconfig: "请粘贴 Kubeconfig 内容",
    config_err_ip_required: "请输入IP",
    config_err_ip_port_required: "请输入IP和端口",
    config_err_db_required: "请输入主机、端口和账号",
    config_confirm_delete_host: "确定删除主机",
    config_confirm_delete_mw: "确定删除",
    config_confirm_delete_db: "确定删除数据库",
    config_added: "已添加",
    config_btn_reset: "重置配置",
    config_tab_alerts: "告警推送",
    config_tab_patrol: "巡检配置",
    config_patrol_hint: "调度、钉钉、JSON 与报告推送统一配置。定点：正常/异常都发；间隔：仅异常发送。一次巡检三通道并行，共用额度本轮只计 1 次。",
    config_patrol_save: "保存巡检配置",
    config_alerts_dingtalk_section: "钉钉告警",
    config_alerts_schedule_hint: "告警时段、间隔/定点、每日推送次数与定时巡检共用。",
    config_alerts_json_section: "JSON 告警",
    config_alerts_save: "保存告警配置",
    config_aw_intro: "存在巡检异常时，向下方地址 POST JSON。可与钉钉同时启用。",
    config_aw_enabled: "启用 JSON 告警推送",
    config_aw_url: "告警接收地址（HTTP POST，空则不发送）",
    config_aw_source_system_hint: "JSON 字段 sourceSystem 与「仪表盘标题」（页面左上角/配置中设置）一致，无需单独填写。",
    config_aw_alert_type: "告警类型 alertType",
    config_aw_title: "标题 title",
    config_aw_follow_dingtalk: "告警时段与钉钉配置一致",
    config_aw_time_range: "JSON 告警时段",
    config_aw_interval_hours: "巡检间隔（小时）",
    config_aw_interval_hint: "仅启用 JSON、未启用钉钉时，用此间隔注册定时任务",
    config_aw_max_per_day: "每日最多推送次数",
    config_aw_max_per_day_hint: "0 表示不限制",
    config_aw_headers: "HTTP 请求头（JSON，如 Authorization）",
    config_aw_payload_extra: "附加字段 payload_extra（JSON 对象，深度合并到默认正文）",
    config_aw_payload_extra_hint: "可在 summary 下增加自定义键；若写 summary.categories，会整段替换默认四类统计（非逐项追加）。",
    config_aw_payload_template: "覆盖合并 payload_template（JSON 对象，在 payload_extra 之后再次深度合并）",
    config_aw_json_err: "JSON 格式错误：",
    config_dingtalk_enabled: "启用钉钉告警",
    config_dingtalk_webhook: "机器人 Webhook URL",
    config_dingtalk_webhook_placeholder: "https://oapi.dingtalk.com/robot/send?access_token=...",
    config_dingtalk_secret: "加签 Secret（可选）",
    config_dingtalk_time_range: "告警时段",
    config_dingtalk_time_hint: "仅在此时间段内由服务端定时巡检并发钉钉",
    config_dingtalk_interval_hours: "巡检间隔（小时）",
    config_dingtalk_interval_hint: "在告警时段内每隔多少小时整点执行一次全量巡检（如 1=每小时）",
    config_dingtalk_max_per_day: "每日最多告警次数",
    config_dingtalk_max_per_day_hint: "（0 不限制；如填 1 则当日最多发 1 条钉钉）",
    config_dingtalk_at_all: "@所有人",
    config_dingtalk_at_mobiles: "@指定人（手机号，多个用逗号分隔）",
    config_dingtalk_at_mobiles_placeholder: "13800138000,13900139000",
    config_dingtalk_report_link: "内网报告查看地址（可选）",
    config_dingtalk_report_link_placeholder: "http://<RECEIVER_HOST>:<RECEIVER_PORT>",
    config_dingtalk_report_link_hint: "告警消息表格下方追加当日报告链接；留空则从接收端 URL 自动推导",
    config_reset_title: "重置配置",
    config_reset_hint: "选择要重置为空的配置项，确定后不可恢复。",
    config_tab_schedule: "定时巡检",
    config_schedule_enabled: "启用定时巡检",
    config_schedule_hint: "钉钉、JSON、报告推送共用下方时段/间隔/定点/次数。有巡检异常时一并发送。",
    config_schedule_policy_section: "调度与额度",
    config_schedule_time_range: "巡检时段",
    config_schedule_time_hint: "仅在此时段内执行并允许推送",
    config_schedule_interval_enabled: "启用间隔巡检",
    config_schedule_interval_enabled_hint: "开启=仅异常发送；关闭=按定点时刻，正常/异常都发",
    config_schedule_interval_hours: "巡检间隔（小时）",
    config_schedule_fixed_times: "定点时刻",
    config_schedule_fixed_times_placeholder: "10:00,14:00",
    config_schedule_fixed_times_hint: "多个用逗号分隔；定点模式下正常与异常都会推送",
    config_schedule_export_local: "生成本地 HTML 报告",
    config_schedule_output_dir: "报告输出目录",
    config_schedule_output_dir_placeholder: "report",
    config_schedule_push_section: "推送到报告接收服务",
    config_schedule_push_enabled: "启用推送",
    config_schedule_receiver_url: "接收端地址",
    config_schedule_receiver_api_key: "API Key",
    config_schedule_hmac_secret: "HMAC Secret",
    config_schedule_max_pushes: "每日最多推送次数（共用）",
    config_schedule_max_pushes_hint: "0 不限制；一次巡检并行发送三通道，本轮成功只计 1 次",
    config_schedule_only_abnormal: "仅在有异常时推送",
    config_schedule_verify_ssl: "校验 HTTPS 证书",
    config_schedule_source_hint: "sourceSystem 取仪表盘标题；opsProjectCode 取 JSON 告警 payload_extra 中的值。",
    config_tab_thresholds: "阈值设置",
    config_thresholds_hint: "超过该百分比时主机巡检判定为异常。",
    config_threshold_cpu: "CPU 阈值 (%)",
    config_threshold_memory: "内存阈值 (%)",
    config_threshold_disk: "磁盘/存储阈值 (%)",
    config_threshold_disk_mounts: "磁盘巡检挂载点（逗号分隔）",
    config_threshold_disk_mounts_placeholder: "/,/data,/var,/usr,/home",
    config_schedule_verify: "验证定时任务",
    config_schedule_daily_random: "启用每日随机时间巡检",
    config_schedule_daily_window: "随机时间窗口",
    config_schedule_daily_random_hint: "每天在窗口内随机选一个时刻巡检并把结果发到所有已启用通道（正常与异常都发）",
    cm_cred_title: "从 K8S ConfigMap 提取凭据",
    cm_cred_hint: "自动读取 ConfigMap 中 *_USER/*_PASSWORD/*_PORT，按类型+端口匹配回填到中间件与数据库",
    cm_cred_btn: "提取并回填",
    cm_cred_running: "正在从 K8S ConfigMap 读取配置…",
    cm_cred_done: "ConfigMap 凭据提取完成",
    cred_pending_title: "自动提取到的凭据（请确认后写入）",
    cred_pending_use: "采用",
    cred_confirm_write: "确认写入",
    cred_pending_ignore: "忽略",
    cred_pending_none: "请至少勾选一项",
    cred_confirm_done: "凭据已确认写入",
    config_edit: "修改",
    config_bulk_delete: "批量删除",
    config_bulk_hint: "已选择项",
    config_bulk_none: "请先勾选要删除的项",
    config_bulk_confirm: "确认删除选中的 {n} 项？删除后不可恢复",
    config_bulk_done: "已删除 {n} 项",
    config_edit_port: "端口",
    config_edit_user: "账号",
    config_edit_pwd: "密码",
    config_edit_name: "名称",
    config_reset_all: "全选",
    config_reset_cancel: "取消",
    config_reset_confirm: "确定重置",
    btn_component: "组件",
    btn_discover: "🔎 自动探测",
    component_total_label: "组件巡检总数",
    component_unit: "个组件",
    th_comp_name: "名称",
    th_comp_type: "类型",
    th_comp_target: "目标",
    th_comp_items: "巡检项结果",
    config_tab_components: "组件",
    config_comp_section_title: "组件巡检配置（清单深度检查项；自动探测结果也会填入这里）",
    config_comp_hint: "按《巡检报告-组件状态检查》清单执行深度巡检：MySQL/PostgreSQL 性能与锁、Redis 主从与性能、Elasticsearch 集群与分片、Nacos、Nginx、RocketMQ、XXL-JOB、EMQX、Cassandra；无法自动探测的细项以「手动」列出，留待人工填写。",
    config_comp_th_type: "类型",
    config_comp_th_enabled: "巡检",
    comp_edit: "编辑",
    comp_update: "更新",
    comp_cancel_edit: "取消编辑",
    comp_added: "组件已添加",
    comp_updated: "组件已更新",
    comp_extra_invalid: "高级参数不是合法 JSON，已忽略",
    comp_confirm_delete: "确定删除该组件？",
    discover_title: "自动探测",
    discover_hint: "填一个探测范围即可开始（支持单 IP、CIDR 如 192.168.1.0/24、末段范围如 10.0.0.1-50，多个用逗号分隔）。主机探测的账号密码由你填写；探测结果勾选导入后才会参与巡检，不导入即不巡检。",
    discover_targets_label: "探测范围",
    discover_btn_hosts: "探测主机(SSH)",
    discover_btn_services: "探测服务端口",
    discover_btn_k8s: "探测 K8S(kubeconfig)",
    discover_btn_auto: "⚡ 一键探测并导入",
    discover_svc_ports_label: "服务端口：",
    discover_import_as: "将勾选结果导入为",
    discover_btn_import: "导入所选",
    discover_th_service: "类型/结果",
    discover_th_detail: "详情",
    discover_running: "探测中，请稍候…",
    discover_none: "未发现可导入的资源",
    discover_imported: "已导入 {0} 条",
    discover_k8s_none: "本机未发现 kubeconfig 文件",
    discover_k8s_import: "导入",
    discover_need_targets: "请先填写探测范围",
    nacos_cred_title: "从 Nacos 自动提取凭据",
    nacos_cred_hint: "自动读取 Nacos 配置中心里 ES/Cassandra/Redis/MQ/XXL-JOB/MySQL/PostgreSQL 的账号密码",
    nacos_cred_btn: "提取并回填",
    nacos_cred_running: "正在从 Nacos 读取配置…",
    nacos_cred_done: "Nacos 凭据提取完成",
    cred_ssh_hint: "需填该节点的 SSH 账号密码（如 cassandra），端口用 SSH 端口",
    cred_pwd_ph: "密码",
    item_status: "结果",
    comp_detail: "说明",
    component_section_title: "组件巡检（按《巡检报告-组件状态检查》清单深度检查）",
    discover_cred_title: "补填凭据（数据库/组件巡检需要账号密码；填写后点保存即生效）",
    discover_cred_kind: "类别",
    discover_cred_save: "保存凭据",
    discover_cred_saved: "凭据已保存",
    discover_dest_hint: "导入落点：主机 → 配置管理-主机；中间件（含 Elasticsearch/Nacos/EMQX/Cassandra 等深度巡检项）→ 配置管理-中间件；数据库(MySQL/PostgreSQL/Redis，含锁等待/死锁/长事务/慢SQL/主从等深度检查) → 配置管理-数据库。下方需凭据的项目请补填账号密码后保存，再点「开始巡检」。",
    status_sort_tip: "点击切换：异常优先 / 正常优先"
  },
  en: {
    title: "IOC Inspection Dashboard",
    subtitle: "Real-time Monitoring · Visualization · O&M Support",

    host_total_label: "Total Hosts",
    core_overview_title: "Core Metrics Overview",
    host_unit: "servers",
    middleware_total_label: "Total Middleware",
    middleware_unit: "components",
    k8s_total_label: "Total K8S Services",
    k8s_unit: "services",

    badge_all_ok: "All healthy",
    badge_has_abnormal: "Abnormal",
    badge_no_abnormal: "No issues",
    badge_all_running: "All running",
    rate_label: "Healthy rate",

    btn_lang_zh: "ZH",
    btn_lang_en: "EN",
    btn_hosts: "Hosts",
    btn_middleware: "Middleware",
    btn_k8s: "K8S",
    btn_database: "Database",
    database_total_label: "Total Databases",
    database_unit: "databases",

    th_host_ip: "IP",
    th_host_name: "Name",
    th_host_cpu: "CPU%",
    th_host_mem: "Memory%",
    th_host_disk: "Disk%",
    th_host_status: "Status",
    loading_text: "Inspecting...",

    th_mw_ip: "IP",
    th_mw_name: "Middleware",
    th_mw_port: "Port",
    th_mw_status: "Status",

    th_k8s_cluster: "Cluster",
    th_k8s_ns: "Namespace",
    th_k8s_pod: "Pod",
    th_k8s_status: "Status",
    th_k8s_restarts: "Restarts",
    th_db_host: "Host",
    th_db_port: "Port",
    th_db_name: "Database",
    th_db_type: "Type",
    th_db_status: "Status",
    th_db_count: "Database Count",
    th_db_size: "Data Size(GB)",
    th_db_deep: "Deep Checks (locks/slow SQL/replication)",
    th_db_slow: "Slow SQL",
    th_db_slow_btn: "View",
    slowsql_title: "Slow SQL list",
    slowsql_loading: "Loading… (does not block inspection)",
    slowsql_empty: "No slow query captured",
    slowsql_error: "Failed to fetch slow SQL",
    slowsql_col_count: "Count",
    slowsql_col_total: "Total",
    slowsql_col_avg: "Avg",
    slowsql_export_html: "Export HTML",
    slowsql_over: "Over",
    slowsql_threshold: "Threshold",
    slowsql_over_count: "Over threshold",
    config_threshold_slow_query: "Slow SQL threshold (sec)",
    config_threshold_slow_query_hint: "Queries running longer than this many seconds are flagged as slow SQL (MySQL/PostgreSQL: currently running queries; Redis: SLOWLOG). Over-threshold rows are marked in the slow SQL list.",
    slowsql_export_excel: "Export Excel",
    slowsql_load_first: "Please view the slow SQL list first",
    btn_security_inspect: "Security Audit",
    security_title: "Security inspection results (daily security checklist)",
    security_running: "Running security inspection (SSH checks may take a while)…",
    security_error: "Security inspection failed",
    security_more: "Check method / criteria / remediation",
    security_target: "Target",
    security_method: "Check method",
    security_criteria: "Pass criteria",
    security_action: "Remediation",
    security_total: "Total",
    security_abnormal: "Abnormal",
    security_warn: "Warning",
    security_normal: "Normal",
    security_items: "items",
    security_filter_all: "All",
    security_filter_bad: "Abnormal only",
    security_filter_warn: "Abnormal + warning",
    security_rerun: "Re-run",
    security_empty: "No item matches the current filter",
    security_no_data: "No security inspection result yet, click \"Re-run\" to start",
    security_assets: "Assets",
    security_risk_all: "All risks",
    security_risk_high: "High risk",
    security_risk_mid: "Medium risk",
    security_risk_low: "Low risk",
    btn_security_tab: "Security",
    detail_backup_title: "Backup result",
    detail_backup_status: "Backup status",
    detail_backup_detail: "Backup detail",
    detail_backup_task: "Backup task",
    detail_backup_cron: "Schedule",
    detail_backup_result: "Result",
    detail_backup_script: "Script",
    config_threshold_growth: "Resource growth threshold (percentage points)",
    config_threshold_growth_hint: "CPU / memory / disk rising more than this many percentage points versus the previous inspection is marked abnormal; 0 disables it.",
    th_host_backup: "Backup",
    backup_ok: "Backed up",
    backup_bad: "Backup issue",
    backup_no_task: "No backup task",
    backup_not_probed: "Not probed",
    db_detail_db_count: "Database Count",
    db_detail_db_list: "Database List",
    db_detail_memory: "Memory Usage",
    db_detail_disk_size: "Data Size",
    db_detail_cpu: "CPU Usage",
    db_detail_memory: "Memory Usage",
    db_detail_disk: "Disk Usage",

    status_normal: "Normal",
    status_warning: "Warning",
    status_abnormal: "Abnormal",

    normal: "Normal",
    abnormal: "Abnormal",

    btn_charts: "📊 Charts",
    btn_config_manage: "⚙️ Config",
    btn_table: "📋 Table",
    chart_host_status: "Host Status Distribution",
    chart_middleware_status: "Middleware Status Distribution",
    chart_k8s_status: "K8S Service Status Distribution",
    chart_host_cpu: "Host CPU Usage",
    chart_host_memory: "Host Memory Usage",
    chart_host_disk: "Host Disk Usage",
    chart_database_status: "Database Status Distribution",
    chart_database_conn: "Database Connection Usage",
    chart_database_cache: "Database Cache Hit Rate",
    chart_overview: "Overall Overview",
    modal_title: "Host Details",
    detail_ip: "IP Address",
    detail_cpu: "CPU Usage",
    detail_memory: "Memory Usage",
    detail_disk: "Disk Usage",
    detail_status: "Status",
    detail_alerts: "Alerts",
    detail_login: "Recent Logins",
    detail_system: "System Info",
    detail_disks_title: "Watched disk mounts",
    detail_disk_mount: "Mount",
    detail_disk_watch_state: "State",
    detail_disk_state_no_mount: "No mount at this path",
    detail_disk_size: "Size",
    detail_disk_used: "Used",
    detail_disk_avail: "Avail",
    detail_disk_use_pct: "Use%",
    no_alerts: "No alerts",
    no_login: "No login records",
    close: "Close",
    os: "Operating System",
    uptime: "Uptime",
    load_detail_error: "Failed to load details",
    btn_export_html: "Export HTML",
    btn_export_xlsx: "Export Excel",
    btn_start_inspect: "Start Inspection",
    btn_stop_inspect: "Stop Inspection",
    status_inspecting: "Inspecting...",
    status_stopped: "Stopped",
    empty_table_msg: "Click \"Start Inspection\" once to load hosts, middleware, K8S, databases, etc.",
    db_modal_title: "Database Details",
    db_detail_host: "Host",
    db_detail_port: "Port",
    db_detail_name: "Database",
    db_detail_type: "Type",
    db_detail_conn_usage: "Connection Usage",
    db_detail_slow_queries: "Slow Queries",
    db_detail_cache_hit: "Cache Hit Rate",
    db_detail_max_conn: "Max Connections",
    db_detail_curr_conn: "Current Connections",
    db_thresholds: "Current Thresholds",
    db_suggestions: "Suggestions",
    db_threshold_max_conn: "Max Connections Threshold",
    db_threshold_cache_hit: "Cache Hit Rate Threshold",
    db_threshold_conn_timeout: "Connection Timeout",
    db_threshold_slow_query: "Slow Query Time Threshold",
    db_detail_redis_memory: "Memory Usage",
    db_detail_redis_uptime: "Uptime",
    db_detail_redis_version: "Redis Version",
    db_detail_redis_role: "Role",
    db_detail_deep_title: "Deep inspection items",
    db_detail_deep_item: "Item",
    db_detail_deep_result: "Result",
    db_detail_deep_detail: "Detail",
    db_detail_metrics_note: "Metrics",
    db_detail_metrics_note_text: "No MySQL-style metrics for this type; see \"Deep inspection items\" below",
    unit_second: "seconds",
    unit_day: "days",

    k8s_modal_title: "Pod Details",
    k8s_detail_cluster: "Cluster",
    k8s_detail_namespace: "Namespace",
    k8s_detail_pod: "Pod",
    k8s_detail_phase: "Phase",
    k8s_detail_containers: "Container Status & Issues",
    k8s_detail_container_name: "Container",
    k8s_detail_restarts: "Restarts",
    k8s_detail_ready: "Ready",
    k8s_detail_state: "State",
    k8s_detail_reason: "Reason",
    k8s_detail_message: "Message",
    k8s_detail_events: "Events",
    k8s_detail_no_issues: "No issues",
    k8s_detail_last_exit: "Last exit",
    k8s_restarted_within_days: "Restarted within {0} days",
    k8s_restarted_days_ago: "Restarted {0} days ago",

    config_manage_title: "Config Manage",
    config_theme_title: "Theme Title",
    config_save_title: "Save",
    config_tab_hosts: "Hosts",
    config_tab_middleware: "Middleware",
    config_tab_databases: "Databases",
    config_tab_k8s: "K8S",
    config_add: "Add",
    config_batch_add: "Batch Add",
    config_delete: "Delete",
    config_empty: "No data",
    config_th_ip: "IP",
    config_th_user: "User",
    config_auto_cred: "Auto fetch credential",
    config_mw_auto_cred_ok: "Credentials fetched and saved",
    config_mw_auto_cred_failed: "Could not fetch credentials automatically, please fill manually",
    config_mw_auto_cred_multi: "Multiple instances of this service exist in the ConfigMap, please choose one:",
    config_th_port: "Port",
    config_th_name: "Name",
    config_th_action: "Action",
    config_th_host_name: "Name",
    config_th_db_host: "Host",
    config_th_db_port: "Port",
    config_th_db_user: "User",
    config_th_type: "Type",
    config_placeholder_host_ip: "IP",
    config_placeholder_host_user_opt: "User (optional)",
    config_placeholder_host_pwd_opt: "Password (optional)",
    config_placeholder_host_name_opt: "Name (optional)",
    config_placeholder_host_batch: "Batch add: IP or IP:port or IP:port:user:pwd:name (port default 22)",
    config_placeholder_mw_ip: "IP",
    config_placeholder_mw_port: "Port",
    config_placeholder_mw_name_opt: "Name (optional)",
    config_placeholder_mw_batch: "Batch add, one per line: IP:PORT or IP:PORT:NAME",
    config_placeholder_db_host: "IP",
    config_placeholder_db_port: "Port",
    config_placeholder_db_user: "User",
    config_placeholder_db_pwd: "Password",
    config_placeholder_db_batch: "Batch add, one per line: host:port:user:password:type",
    config_k8s_name: "Name",
    config_k8s_kubeconfig: "Kubeconfig content",
    config_k8s_add: "Add",
    config_k8s_set_active: "Set active",
    config_k8s_current: "Current",
    config_k8s_saved: "Saved",
    config_placeholder_k8s_name: "my-cluster",
    config_placeholder_k8s_kubeconfig: "Paste full kubeconfig content...",
    config_k8s_watch_namespaces: "Namespaces to inspect (optional)",
    config_k8s_per_cluster_hint: "Each cluster row: use the dropdown for \"Inspect all\" or \"Selected only\"; if \"Selected only\", click \"Choose namespaces\". Default is all namespaces.",
    config_k8s_restart_days: "Pod restart alert window (days)",
    config_k8s_restart_days_hint: "Only restarts within the last N days are counted; empty or invalid uses 3. Range 1–365.",
    config_k8s_restart_count: "Pod restart count threshold",
    config_k8s_restart_count_hint: "e.g. 5: only pods restarted 5+ times within the last N days are abnormal. Default 5.",
    config_k8s_cert_expiry_days: "K8S client cert expiry warning (days)",
    config_k8s_cert_expiry_days_hint: "If a kubeconfig client cert expires within N days (or already expired), include in DingTalk/JSON inspection alerts; 0 disables. Default 7.",
    config_k8s_cert_user_scope: "Cert check scope",
    config_k8s_cert_user_scope_all: "Check client certs for all users in kubeconfig",
    config_k8s_cert_user_scope_admin: "Admin users only (user name admin or kubernetes-admin)",
    config_k8s_cert_user_scope_hint: "Entries without a parsed user name are skipped in admin-only mode.",
    config_k8s_ns_mode_all: "Inspect all namespaces",
    config_k8s_ns_mode_selected: "Only inspect namespaces below (checked)",
    config_k8s_ns_mode_selected_short: "Selected only",
    config_k8s_pick_ns: "Choose namespaces",
    config_k8s_load_ns: "Load list from cluster(s)",
    config_k8s_ns_select_all: "Select all",
    config_k8s_ns_clear: "Select none",
    config_k8s_ns_group_all: "All in group",
    config_k8s_ns_group_none: "Clear group",
    config_k8s_ns_list_title: "Namespaces",
    config_k8s_ns_loading: "Loading namespaces…",
    config_k8s_ns_none: "No namespaces returned (check cluster and RBAC)",
    config_k8s_ns_need_one: "Select at least one namespace, or choose \"Inspect all namespaces\" in the dropdown.",
    config_k8s_ns_modal_ok: "OK",
    config_k8s_ns_modal_cancel: "Cancel",
    config_k8s_save: "Save configuration",
    config_k8s_watch_namespaces_hint: "Each cluster has its own inspection scope; legacy global namespace list is migrated on first load.",
    config_k8s_save_watch: "Save namespaces",
    config_err_k8s_name: "Please enter name",
    config_err_k8s_kubeconfig: "Please paste Kubeconfig content",
    config_err_ip_required: "Please enter IP",
    config_err_ip_port_required: "Please enter IP and port",
    config_err_db_required: "Please enter host, port and user",
    config_confirm_delete_host: "Delete host",
    config_confirm_delete_mw: "Delete",
    config_confirm_delete_db: "Delete database",
    config_added: "Added",
    config_btn_reset: "Reset config",
    config_tab_alerts: "Alerts",
    config_tab_patrol: "Inspection",
    config_patrol_hint: "Schedule, DingTalk, JSON, and report push in one place. Fixed times: always send. Interval: only when abnormal. One inspection → three channels in parallel; quota +1 per round.",
    config_patrol_save: "Save inspection settings",
    config_alerts_dingtalk_section: "DingTalk",
    config_alerts_schedule_hint: "Time window, interval/fixed times, and daily quota are shared.",
    config_alerts_json_section: "JSON Alert",
    config_alerts_save: "Save alert settings",
    config_aw_intro: "When there are inspection abnormalities, POST JSON to the URL below. Can be used with DingTalk.",
    config_aw_enabled: "Enable JSON alert webhook",
    config_aw_url: "Alert URL (HTTP POST, leave empty to disable)",
    config_aw_source_system_hint: "Field sourceSystem matches dashboard title (top-left / config).",
    config_aw_alert_type: "alertType",
    config_aw_title: "title",
    config_aw_follow_dingtalk: "Use same time window as DingTalk",
    config_aw_time_range: "JSON alert time window",
    config_aw_interval_hours: "Inspection interval (hours)",
    config_aw_interval_hint: "When only JSON is enabled (DingTalk off), this interval registers the cron job",
    config_aw_max_per_day: "Max pushes per day",
    config_aw_max_per_day_hint: "0 = unlimited",
    config_aw_headers: "HTTP headers (JSON, e.g. Authorization)",
    config_aw_payload_extra: "payload_extra (JSON object, deep-merged into default body)",
    config_aw_payload_extra_hint: "Add custom keys under summary; if you set summary.categories, it replaces the default four-category array (not appended item-by-item).",
    config_aw_payload_template: "payload_template (JSON object, deep-merged after payload_extra)",
    config_aw_json_err: "Invalid JSON: ",
    config_dingtalk_enabled: "Enable DingTalk alert",
    config_dingtalk_webhook: "Robot Webhook URL",
    config_dingtalk_webhook_placeholder: "https://oapi.dingtalk.com/robot/send?access_token=...",
    config_dingtalk_secret: "Secret (optional)",
    config_dingtalk_time_range: "Alert time range",
    config_dingtalk_time_hint: "Server runs scheduled inspection and may send DingTalk in this window",
    config_dingtalk_interval_hours: "Inspection interval (hours)",
    config_dingtalk_interval_hint: "Run full inspection every N hours on the hour within the alert window (e.g. 1 = hourly)",
    config_dingtalk_max_per_day: "Max alerts per day",
    config_dingtalk_max_per_day_hint: "(0 = unlimited; e.g. 1 = at most one DingTalk message per day)",
    config_dingtalk_at_all: "@All",
    config_dingtalk_at_mobiles: "@By mobile (comma-separated)",
    config_dingtalk_at_mobiles_placeholder: "13800138000,13900139000",
    config_dingtalk_report_link: "Intranet report URL (optional)",
    config_dingtalk_report_link_placeholder: "http://<RECEIVER_HOST>:<RECEIVER_PORT>",
    config_dingtalk_report_link_hint: "Appended below the alert table; leave empty to derive from receiver URL",
    config_reset_title: "Reset configuration",
    config_reset_hint: "Select items to reset to empty. This cannot be undone.",
    config_tab_schedule: "Scheduled inspection",
    config_schedule_enabled: "Enable scheduled inspection",
    config_schedule_hint: "DingTalk, JSON, and report push share the window / interval / fixed times / daily quota below.",
    config_schedule_policy_section: "Schedule & quota",
    config_schedule_time_range: "Inspection window",
    config_schedule_time_hint: "Only run and allow pushes within this window",
    config_schedule_interval_enabled: "Enable interval mode",
    config_schedule_interval_enabled_hint: "On = only when abnormal; Off = fixed times, always send",
    config_schedule_interval_hours: "Interval (hours)",
    config_schedule_fixed_times: "Fixed times",
    config_schedule_fixed_times_placeholder: "10:00,14:00",
    config_schedule_fixed_times_hint: "Comma-separated; fixed mode sends on both normal and abnormal",
    config_schedule_export_local: "Export local HTML report",
    config_schedule_output_dir: "Report output directory",
    config_schedule_output_dir_placeholder: "report",
    config_schedule_push_section: "Push to report receiver",
    config_schedule_push_enabled: "Enable push",
    config_schedule_receiver_url: "Receiver URL",
    config_schedule_receiver_api_key: "API Key",
    config_schedule_hmac_secret: "HMAC Secret",
    config_schedule_max_pushes: "Max pushes per day (shared)",
    config_schedule_max_pushes_hint: "0 = unlimited; one inspection / parallel send counts as 1",
    config_schedule_only_abnormal: "Push only when abnormal",
    config_schedule_verify_ssl: "Verify HTTPS certificate",
    config_schedule_source_hint: "sourceSystem uses dashboard title; opsProjectCode uses alert_webhook.payload_extra.",
    config_tab_thresholds: "Thresholds",
    config_thresholds_hint: "Host is marked abnormal when usage exceeds these percentages.",
    config_threshold_cpu: "CPU (%)",
    config_threshold_memory: "Memory (%)",
    config_threshold_disk: "Disk/Storage (%)",
    config_threshold_disk_mounts: "Disk watch paths (comma-separated)",
    config_threshold_disk_mounts_placeholder: "/,/data,/var,/usr,/home",
    config_schedule_verify: "Verify schedule",
    config_schedule_daily_random: "Enable daily random-time inspection",
    config_schedule_daily_window: "Random time window",
    config_schedule_daily_random_hint: "Picks one random moment in the window daily and sends results to every enabled channel (normal or abnormal)",
    cm_cred_title: "Extract credentials from K8S ConfigMap",
    cm_cred_hint: "Reads *_USER/*_PASSWORD/*_PORT and fills middleware/database entries by type+port",
    cm_cred_btn: "Extract & fill",
    cm_cred_running: "Reading K8S ConfigMap…",
    cm_cred_done: "ConfigMap credential extraction done",
    cred_pending_title: "Auto-extracted credentials (confirm before writing)",
    cred_pending_use: "Use",
    cred_confirm_write: "Confirm & write",
    cred_pending_ignore: "Ignore",
    cred_pending_none: "Please select at least one item",
    cred_confirm_done: "Credentials confirmed and written",
    config_edit: "Edit",
    config_bulk_delete: "Delete selected",
    config_bulk_hint: "Selected items",
    config_bulk_none: "Please select items to delete",
    config_bulk_confirm: "Delete {n} selected item(s)? This cannot be undone",
    config_bulk_done: "{n} item(s) deleted",
    config_edit_port: "Port",
    config_edit_user: "Username",
    config_edit_pwd: "Password",
    config_edit_name: "Name",
    config_reset_all: "Select all",
    config_reset_cancel: "Cancel",
    config_reset_confirm: "Confirm reset",
    btn_component: "Components",
    btn_discover: "🔎 Discovery",
    component_total_label: "Components",
    component_unit: "components",
    th_comp_name: "Name",
    th_comp_type: "Type",
    th_comp_target: "Target",
    th_comp_items: "Check Results",
    config_tab_components: "Components",
    config_comp_section_title: "Component check configuration (also filled by auto discovery)",
    config_comp_hint: "Deep checks per the component checklist: MySQL/PostgreSQL locks & slow SQL, Redis replication & performance, Elasticsearch cluster & shards, Nacos, Nginx, RocketMQ, XXL-JOB, EMQX, Cassandra. Items that cannot be auto-checked are listed as Manual for human confirmation.",
    config_comp_th_type: "Type",
    config_comp_th_enabled: "Inspect",
    comp_edit: "Edit",
    comp_update: "Update",
    comp_cancel_edit: "Cancel",
    comp_added: "Component added",
    comp_updated: "Component updated",
    comp_extra_invalid: "Extra JSON invalid, ignored",
    comp_confirm_delete: "Delete this component?",
    discover_title: "Auto Discovery",
    discover_hint: "Enter a target range (single IP, CIDR like 192.168.1.0/24, or last-octet range like 10.0.0.1-50). SSH credentials are filled by you. Only imported resources are inspected.",
    discover_targets_label: "Targets",
    discover_btn_hosts: "Probe hosts (SSH)",
    discover_btn_services: "Probe service ports",
    discover_btn_k8s: "Probe K8S (kubeconfig)",
    discover_btn_auto: "⚡ Auto Discover & Import",
    discover_svc_ports_label: "Ports:",
    discover_import_as: "Import checked as",
    discover_btn_import: "Import selected",
    discover_th_service: "Type/Result",
    discover_th_detail: "Detail",
    discover_running: "Scanning, please wait…",
    discover_none: "No importable resources found",
    discover_imported: "Imported {0}",
    discover_k8s_none: "No kubeconfig found on this host",
    discover_k8s_import: "Import",
    discover_need_targets: "Please enter target range first",
    nacos_cred_title: "Extract credentials from Nacos",
    nacos_cred_hint: "Read admin accounts of ES/Cassandra/Redis/MQ/XXL-JOB/MySQL/PostgreSQL from Nacos configs",
    nacos_cred_btn: "Extract & fill",
    nacos_cred_running: "Reading Nacos configs…",
    nacos_cred_done: "Nacos credential extraction done",
    cred_ssh_hint: "SSH account/password of the node (e.g. cassandra) is required",
    cred_pwd_ph: "Password",
    item_status: "Result",
    comp_detail: "Detail",
    component_section_title: "Component checks (per the component checklist)",
    discover_cred_title: "Fill in credentials (needed by database/component checks; takes effect after save)",
    discover_cred_kind: "Kind",
    discover_cred_save: "Save credentials",
    discover_cred_saved: "Credentials saved",
    discover_dest_hint: "Imported into: hosts / middleware (including ES/Nacos/EMQX/Cassandra deep checks) / databases (MySQL/PostgreSQL/Redis include lock, deadlock, long transaction, slow SQL and replication checks). Fill in credentials below, save, then run inspection.",
    status_sort_tip: "Click to toggle: abnormal first / normal first"
  }
};

let currentLang = "zh";
let isChartView = false;
let charts = {};
let inspectionInterval = null;
let inspectionIntervalTime = 60000; // 60秒刷新一次
/** 是否已执行过一次「全量巡检」（点击开始巡检后各表有数据，切换标签直接展示） */
let hasInspectionData = false;
/** 本次点击「开始巡检」后的会话：用于按钮文案与避免重复启动 */
let inspectionSessionActive = false;
/** 用户点「停止」时递增，使进行中的全量巡检 Promise 不再写 UI */
let fullInspectionGeneration = 0;
// 状态列排序：abnormal_first | normal_first
let lastHostData = [];
let lastMiddlewareData = [];
let lastK8sData = [];
let lastDatabaseData = [];
let lastComponentData = [];
let statusSortHost = "abnormal_first";
let statusSortMiddleware = "abnormal_first";
let statusSortK8s = "abnormal_first";
let statusSortDatabase = "abnormal_first";
let statusSortComponent = "abnormal_first";
let discResults = { kind: "", hosts: [], services: [], k8s: [] };
let editingComponentId = "";

function t(key) {
  return (i18n[currentLang] && i18n[currentLang][key]) || key;
}

function toggleCharts() {
  isChartView = !isChartView;
  const tableWrapper = document.getElementById("table-wrapper");
  const chartsContainer = document.getElementById("charts-container");
  const btnCharts = document.getElementById("btn-charts");
  
  if (isChartView) {
    tableWrapper.style.display = "none";
    chartsContainer.style.display = "block";
    btnCharts.innerText = t("btn_table");
    loadCharts();
  } else {
    tableWrapper.style.display = "block";
    chartsContainer.style.display = "none";
    btnCharts.innerText = t("btn_charts");
    destroyCharts();
  }
}

function destroyCharts() {
  Object.values(charts).forEach(chart => {
    if (chart) chart.destroy();
  });
  charts = {};
}

function loadCharts(showLoadingIndicator = true) {
  destroyCharts();
  
  // 检查Chart.js是否加载
  if (typeof Chart === 'undefined') {
    // 如果Chart.js未加载，尝试等待并重试
    let retryCount = 0;
    const maxRetries = 3;
    const checkChart = () => {
      if (typeof Chart !== 'undefined') {
        loadCharts();
        return;
      }
      retryCount++;
      if (retryCount < maxRetries) {
        setTimeout(checkChart, 1000);
      } else {
        const errorMsg = currentLang === "zh" ? "图表库未加载，请检查网络连接" : "Chart library not loaded, please check network connection";
        alert(errorMsg);
      }
    };
    setTimeout(checkChart, 500);
    return;
  }
  
  if (showLoadingIndicator) {
    showLoading(t("loading_text"));
  }
  
  // 加载数据
  Promise.all([
    fetch("/api/hosts").then(r => r.json()),
    fetch("/api/middleware").then(r => r.json()),
    fetch("/api/k8s").then(r => r.json()),
    fetch("/api/databases").then(r => r.json()),
    fetch("/api/summary").then(r => r.json())
  ]).then(([hosts, middleware, k8s, databases, summary]) => {
    // 主机状态饼图
    const hostStatusCtx = document.getElementById("chart-host-status");
    if (hostStatusCtx && summary.host.total > 0) {
      charts.hostStatus = new Chart(hostStatusCtx, {
        type: "pie",
        data: {
          labels: [t("status_normal"), t("status_abnormal")],
          datasets: [{
            data: [summary.host.normal, summary.host.abnormal],
            backgroundColor: ["#10b981", "#ef4444"],
            borderWidth: 2,
            borderColor: "#fff"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom" },
            tooltip: { enabled: true }
          }
        }
      });
    }

    // 中间件状态饼图
    const mwStatusCtx = document.getElementById("chart-middleware-status");
    if (mwStatusCtx && summary.middleware.total > 0) {
      charts.middlewareStatus = new Chart(mwStatusCtx, {
        type: "doughnut",
        data: {
          labels: [t("status_normal"), t("status_abnormal")],
          datasets: [{
            data: [summary.middleware.normal, summary.middleware.abnormal],
            backgroundColor: ["#3b82f6", "#f59e0b"],
            borderWidth: 2,
            borderColor: "#fff"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom" },
            tooltip: { enabled: true }
          }
        }
      });
    }

    // K8S状态饼图
    const k8sStatusCtx = document.getElementById("chart-k8s-status");
    if (k8sStatusCtx && k8s.length > 0) {
      const k8sStatusCount = {};
      k8s.forEach(item => {
        k8sStatusCount[item.status] = (k8sStatusCount[item.status] || 0) + 1;
      });
      if (Object.keys(k8sStatusCount).length > 0) {
        charts.k8sStatus = new Chart(k8sStatusCtx, {
        type: "pie",
        data: {
          labels: Object.keys(k8sStatusCount),
          datasets: [{
            data: Object.values(k8sStatusCount),
            backgroundColor: ["#10b981", "#f59e0b", "#ef4444", "#6b7280"],
            borderWidth: 2,
            borderColor: "#fff"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom" },
            tooltip: { enabled: true }
          }
        }
      });
      }
    }

    // 主机CPU使用率柱状图
    const hostCpuCtx = document.getElementById("chart-host-cpu");
    if (hostCpuCtx && hosts.length > 0) {
      const topHosts = [...hosts].sort((a, b) => b.cpu - a.cpu).slice(0, 10);
      charts.hostCpu = new Chart(hostCpuCtx, {
        type: "bar",
        data: {
          labels: topHosts.map(h => h.ip),
          datasets: [{
            label: "CPU %",
            data: topHosts.map(h => h.cpu),
            backgroundColor: "#3b82f6",
            borderRadius: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: { enabled: true }
          },
          scales: {
            y: {
              beginAtZero: true,
              max: 100,
              ticks: { callback: value => value + "%" }
            }
          }
        }
      });
    }

    // 主机内存使用率柱状图
    const hostMemoryCtx = document.getElementById("chart-host-memory");
    if (hostMemoryCtx && hosts.length > 0) {
      const topHosts = [...hosts].sort((a, b) => b.memory - a.memory).slice(0, 10);
      charts.hostMemory = new Chart(hostMemoryCtx, {
        type: "bar",
        data: {
          labels: topHosts.map(h => h.ip),
          datasets: [{
            label: "Memory %",
            data: topHosts.map(h => h.memory),
            backgroundColor: "#10b981",
            borderRadius: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: { enabled: true }
          },
          scales: {
            y: {
              beginAtZero: true,
              max: 100,
              ticks: { callback: value => value + "%" }
            }
          }
        }
      });
    }

    // 主机磁盘使用率柱状图
    const hostDiskCtx = document.getElementById("chart-host-disk");
    if (hostDiskCtx && hosts.length > 0) {
      const topHosts = [...hosts].filter(h => h.disk !== undefined).sort((a, b) => (b.disk || 0) - (a.disk || 0)).slice(0, 10);
      if (topHosts.length > 0) {
        charts.hostDisk = new Chart(hostDiskCtx, {
          type: "bar",
          data: {
            labels: topHosts.map(h => h.ip),
            datasets: [{
              label: "Disk %",
              data: topHosts.map(h => h.disk || 0),
              backgroundColor: "#f59e0b",
              borderRadius: 6
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: { enabled: true }
            },
            scales: {
              y: {
                beginAtZero: true,
                max: 100,
                ticks: { callback: value => value + "%" }
              }
            }
          }
        });
      }
    }

    // 数据库状态饼图
    const databaseStatusCtx = document.getElementById("chart-database-status");
    if (databaseStatusCtx && summary.database && summary.database.total > 0) {
      charts.databaseStatus = new Chart(databaseStatusCtx, {
        type: "doughnut",
        data: {
          labels: [t("status_normal"), t("status_abnormal")],
          datasets: [{
            data: [summary.database.normal, summary.database.abnormal],
            backgroundColor: ["#8b5cf6", "#f59e0b"],
            borderWidth: 2,
            borderColor: "#fff"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom" },
            tooltip: { enabled: true }
          }
        }
      });
    }

    // 数据库连接使用率柱状图
    const databaseConnCtx = document.getElementById("chart-database-conn");
    if (databaseConnCtx && databases.length > 0) {
      const topDbs = [...databases]
        .filter(db => db.connection_usage !== undefined && db.connection_usage > 0)
        .sort((a, b) => (b.connection_usage || 0) - (a.connection_usage || 0))
        .slice(0, 10);
      if (topDbs.length > 0) {
        charts.databaseConn = new Chart(databaseConnCtx, {
          type: "bar",
          data: {
            labels: topDbs.map(db => `${db.host}:${db.port}`),
            datasets: [{
              label: "Connection Usage %",
              data: topDbs.map(db => db.connection_usage || 0),
              backgroundColor: "#8b5cf6",
              borderRadius: 6
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: { enabled: true }
            },
            scales: {
              y: {
                beginAtZero: true,
                max: 100,
                ticks: { callback: value => value + "%" }
              }
            }
          }
        });
      }
    }

    // 数据库缓存命中率柱状图
    const databaseCacheCtx = document.getElementById("chart-database-cache");
    if (databaseCacheCtx && databases.length > 0) {
      const topDbs = [...databases]
        .filter(db => db.cache_hit_rate !== undefined && db.cache_hit_rate > 0)
        .sort((a, b) => (a.cache_hit_rate || 0) - (b.cache_hit_rate || 0))
        .slice(0, 10);
      if (topDbs.length > 0) {
        charts.databaseCache = new Chart(databaseCacheCtx, {
          type: "bar",
          data: {
            labels: topDbs.map(db => `${db.host}:${db.port}`),
            datasets: [{
              label: "Cache Hit Rate %",
              data: topDbs.map(db => db.cache_hit_rate || 0),
              backgroundColor: "#06b6d4",
              borderRadius: 6
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: { enabled: true }
            },
            scales: {
              y: {
                beginAtZero: true,
                max: 100,
                ticks: { callback: value => value + "%" }
              }
            }
          }
        });
      }
    }

    // 整体概览柱状图
    const overviewCtx = document.getElementById("chart-overview");
    if (overviewCtx) {
      charts.overview = new Chart(overviewCtx, {
        type: "bar",
        data: {
          labels: [t("host_total_label"), t("middleware_total_label"), t("k8s_total_label"), t("database_total_label")],
          datasets: [
            {
              label: t("status_normal"),
              data: [
                summary.host.normal, 
                summary.middleware.normal, 
                summary.k8s.normal,
                summary.database ? summary.database.normal : 0
              ],
              backgroundColor: "#10b981",
              borderRadius: 6
            },
            {
              label: t("status_abnormal"),
              data: [
                summary.host.abnormal, 
                summary.middleware.abnormal, 
                summary.k8s.abnormal,
                summary.database ? summary.database.abnormal : 0
              ],
              backgroundColor: "#ef4444",
              borderRadius: 6
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "top" },
            tooltip: { enabled: true }
          },
          scales: {
            x: { stacked: true },
            y: { stacked: true, beginAtZero: true }
          }
        }
      });
    }
    if (showLoadingIndicator) {
      hideLoading();
    }
  }).catch(err => {
    console.error("Error loading charts:", err);
    if (showLoadingIndicator) {
      hideLoading();
      alert("加载图表数据失败，请稍后重试");
    }
  });
}

function switchLang(lang) {
  currentLang = lang;
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.dataset.i18n;
    if (i18n[lang] && i18n[lang][key]) {
      el.innerText = i18n[lang][key];
    }
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach(el => {
    const key = el.dataset.i18nPlaceholder;
    if (i18n[lang] && i18n[lang][key]) {
      el.setAttribute("placeholder", i18n[lang][key]);
    }
  });
  // 恢复主题名称（避免被 i18n 默认标题覆盖）
  const titleEl = document.getElementById("dashboard-title");
  if (titleEl && titleEl.dataset.dashboardTitle) {
    const customTitle = titleEl.dataset.dashboardTitle;
    titleEl.textContent = customTitle;
    document.title = customTitle;
  }
  // 更新语言按钮高亮
  document.getElementById("btn-lang-zh").classList.toggle("active", lang === "zh");
  document.getElementById("btn-lang-en").classList.toggle("active", lang === "en");
  // 更新图表按钮文字
  const btnCharts = document.getElementById("btn-charts");
  if (btnCharts) {
    btnCharts.innerText = isChartView ? t("btn_table") : t("btn_charts");
  }
  // 更新巡检按钮文字
  updateInspectionButtons();
  // 语言切换时，重新渲染统计和当前视图
  loadSummary();
  if (isChartView) {
    loadCharts();
  } else if (hasInspectionData) {
    renderHostTable(false);
    renderMiddlewareTable(false);
    renderK8sTable(false);
    renderDatabaseTable(false);
    const activeTab = document.querySelector(".tab-btn--active");
    if (activeTab) {
      const tabId = activeTab.id;
      if (tabId === "tab-host") show("table-host");
      else if (tabId === "tab-middleware") show("table-middleware");
      else if (tabId === "tab-k8s") show("table-k8s");
      else if (tabId === "tab-database") show("table-database");
      else if (tabId === "tab-security") { show("table-security"); if (typeof loadSecurityResult === "function") loadSecurityResult(); }
    }
  } else {
    if (document.getElementById("table-host").style.display === "block") {
      loadHosts();
    } else if (document.getElementById("table-middleware").style.display === "block") {
      loadMiddleware();
    } else if (document.getElementById("table-k8s").style.display === "block") {
      loadK8s();
    } else if (document.getElementById("table-database").style.display === "block") {
      loadDatabases();
    }
  }
}

function show(id) {
  ["table-host","table-middleware","table-k8s","table-database","table-security"].forEach(i=>{
    const el = document.getElementById(i);
    if (el) el.style.display="none";
  });
  const target = document.getElementById(id);
  if (target) target.style.display="block";
}

function setTab(type, showLoading = false) {
  // 切换按钮高亮
  ["host","middleware","k8s","database","security"].forEach(t=>{
    const btn = document.getElementById(`tab-${t}`);
    if (!btn) return;
    btn.classList.toggle("tab-btn--active", t === type);
  });
  // 已完成一次全量巡检：各表已有缓存，只切换可见区域
  if (hasInspectionData) {
    if (type === "host") show("table-host");
    else if (type === "middleware") show("table-middleware");
    else if (type === "k8s") show("table-k8s");
    else if (type === "database") show("table-database");
    else if (type === "security") { show("table-security"); if (typeof loadSecurityResult === "function") loadSecurityResult(); }
    return;
  }
  // 只有在巡检中时才加载数据，否则不加载
  if (inspectionInterval) {
    // 巡检中，静默加载数据
    if (type === "host") {
      loadHosts(false);
    } else if (type === "middleware") {
      loadMiddleware(false);
      loadComponents(false);
    } else if (type === "k8s") {
      loadK8s(false);
    } else if (type === "database") {
      loadDatabases(false);
    } else if (type === "security") {
      loadSecurityResult();
    }
  } else {
    // 不在巡检中，只切换标签，不加载数据
    // 显示空表格提示
    if (type === "security") {
      show("table-security");
      loadSecurityResult();
      return;
    }
    const tableId = type === "host" ? "host-table" :
                    type === "middleware" ? "middleware-table" :
                    type === "k8s" ? "k8s-table" : "database-table";
    const tableEl = document.getElementById(tableId);
    if (tableEl) {
      const colCount = type === "host" ? 6 : type === "middleware" ? 4 : type === "k8s" ? 3 : 5;
      const emptyMsg = t("empty_table_msg");
      tableEl.innerHTML = `<tr><td colspan="${colCount}" style="text-align:center;padding:40px;color:#6b7280;">${emptyMsg}</td></tr>`;
    }
    // 显示对应的表格
    show(type === "host" ? "table-host" :
         type === "middleware" ? "table-middleware" :
         type === "k8s" ? "table-k8s" : "table-database");
  }
}

function applySummaryData(d) {
  if (!d) return;
  // 主机卡片
    const hostTotal = d.host.total || 0;
    const hostNormal = d.host.normal || 0;
    const hostAbnormal = d.host.abnormal || 0;
    const hostRate = hostTotal ? Math.round((hostNormal / hostTotal) * 100) : 100;
    document.getElementById("kpi-host-total-number").innerText = hostTotal;
    document.getElementById("kpi-host-subtext").innerText =
      `${t("host_unit")} · ${t("rate_label")} ${hostRate}%`;
    const hostBadge = document.getElementById("kpi-host-badge");
    if (hostTotal === 0) {
      hostBadge.innerText = t("badge_no_abnormal");
      hostBadge.className = "kpi-badge kpi-badge--info";
    } else if (hostAbnormal === 0) {
      hostBadge.innerText = t("badge_all_ok");
      hostBadge.className = "kpi-badge kpi-badge--ok";
    } else {
      hostBadge.innerText = `${t("badge_has_abnormal")} ${hostAbnormal}`;
      hostBadge.className = "kpi-badge kpi-badge--warn";
    }

    // 中间件卡片
    const mwTotal = d.middleware.total || 0;
    const mwNormal = d.middleware.normal || 0;
    const mwAbnormal = d.middleware.abnormal || 0;
    const mwRate = mwTotal ? Math.round((mwNormal / mwTotal) * 100) : 100;
    document.getElementById("kpi-middleware-total-number").innerText = mwTotal;
    document.getElementById("kpi-middleware-subtext").innerText =
      `${t("middleware_unit")} · ${t("rate_label")} ${mwRate}%`;
    const mwBadge = document.getElementById("kpi-middleware-badge");
    if (mwTotal === 0) {
      mwBadge.innerText = t("badge_no_abnormal");
      mwBadge.className = "kpi-badge kpi-badge--info";
    } else if (mwAbnormal === 0) {
      mwBadge.innerText = t("badge_all_ok");
      mwBadge.className = "kpi-badge kpi-badge--ok";
    } else {
      mwBadge.innerText = `${t("badge_has_abnormal")} ${mwAbnormal}`;
      mwBadge.className = "kpi-badge kpi-badge--warn";
    }

    // K8S 卡片
    const kTotal = d.k8s.total || 0;
    const kNormal = d.k8s.normal || 0;
    const kAbnormal = d.k8s.abnormal || 0;
    const kRate = kTotal ? Math.round((kNormal / kTotal) * 100) : 100;
    document.getElementById("kpi-k8s-total-number").innerText = kTotal;
    document.getElementById("kpi-k8s-subtext").innerText =
      `${t("k8s_unit")} · ${t("rate_label")} ${kRate}%`;
    const kBadge = document.getElementById("kpi-k8s-badge");
    if (kTotal === 0) {
      kBadge.innerText = t("badge_no_abnormal");
      kBadge.className = "kpi-badge kpi-badge--info";
    } else if (kAbnormal === 0) {
      kBadge.innerText = t("badge_all_running");
      kBadge.className = "kpi-badge kpi-badge--ok";
    } else {
      kBadge.innerText = `${t("badge_has_abnormal")} ${kAbnormal}`;
      kBadge.className = "kpi-badge kpi-badge--warn";
    }

    // 数据库卡片
    const dbTotal = d.database ? (d.database.total || 0) : 0;
    const dbNormal = d.database ? (d.database.normal || 0) : 0;
    const dbAbnormal = d.database ? (d.database.abnormal || 0) : 0;
    const dbRate = dbTotal ? Math.round((dbNormal / dbTotal) * 100) : 100;
    document.getElementById("kpi-database-total-number").innerText = dbTotal;
    document.getElementById("kpi-database-subtext").innerText =
      `${t("database_unit")} · ${t("rate_label")} ${dbRate}%`;
    const dbBadge = document.getElementById("kpi-database-badge");
    if (dbTotal === 0) {
      dbBadge.innerText = t("badge_no_abnormal");
      dbBadge.className = "kpi-badge kpi-badge--info";
    } else if (dbAbnormal === 0) {
      dbBadge.innerText = t("badge_all_ok");
      dbBadge.className = "kpi-badge kpi-badge--ok";
    } else {
      dbBadge.innerText = `${t("badge_has_abnormal")} ${dbAbnormal}`;
      dbBadge.className = "kpi-badge kpi-badge--warn";
    }

    // 组件卡片已移除（组件巡检结果并入中间件页展示）
}

function loadSummary() {
  fetch("/api/summary").then(r=>r.json()).then(applySummaryData);
}

function showLoading(text) {
  const overlay = document.getElementById("loading-overlay");
  const loadingText = document.getElementById("loading-text");
  if (overlay && loadingText) {
    loadingText.innerText = text || t("loading_text");
    overlay.style.display = "flex";
  }
}

function hideLoading() {
  const overlay = document.getElementById("loading-overlay");
  if (overlay) {
    overlay.style.display = "none";
  }
}

function toggleStatusSort(tableName) {
  if (tableName === "host") { statusSortHost = statusSortHost === "abnormal_first" ? "normal_first" : "abnormal_first"; renderHostTable(); }
  else if (tableName === "middleware") { statusSortMiddleware = statusSortMiddleware === "abnormal_first" ? "normal_first" : "abnormal_first"; renderMiddlewareTable(); }
  else if (tableName === "k8s") { statusSortK8s = statusSortK8s === "abnormal_first" ? "normal_first" : "abnormal_first"; renderK8sTable(); }
  else if (tableName === "database") { statusSortDatabase = statusSortDatabase === "abnormal_first" ? "normal_first" : "abnormal_first"; renderDatabaseTable(); }
  else if (tableName === "component") { statusSortComponent = statusSortComponent === "abnormal_first" ? "normal_first" : "abnormal_first"; renderComponentTable(); }
}

function renderHostTable(switchVisibleTable = true) {
  const d = lastHostData;
  if (!d || !Array.isArray(d)) return;
  const abnormalFirst = statusSortHost === "abnormal_first";
  const sorted = d.slice().sort((a, b) => {
    const aAb = a.status === "异常";
    const bAb = b.status === "异常";
    if (aAb === bAb) return 0;
    return abnormalFirst ? (bAb ? 1 : -1) : (aAb ? 1 : -1);
  });
  const sortIcon = abnormalFirst ? "↓" : "↑";
  let html = `<tr>
    <th>${t("th_host_ip")}</th>
    <th>${t("th_host_name")}</th>
    <th>${t("th_host_cpu")}</th>
    <th>${t("th_host_mem")}</th>
    <th>${t("th_host_disk")}</th>
    <th>${t("th_host_backup")}</th>
    <th class="sortable sort-by-status" onclick="toggleStatusSort('host')" title="${t("status_sort_tip")}">${t("th_host_status")} <span class="sort-arrow">${sortIcon}</span></th>
  </tr>`;
  sorted.forEach(i=>{
    const statusText = i.status === "正常" ? t("status_normal") : i.status === "异常" ? t("status_abnormal") : i.status;
    const cls = i.status === "正常" ? "status-pill status-pill--ok" : i.status === "异常" ? "status-pill status-pill--warn" : "status-pill";
    const disk = i.disk !== undefined ? i.disk : "-";
    const name = i.name ? i.name : "-";
    const bk = i.backup || {};
    let bkHtml = `<span style="color:#9ca3af;">-</span>`;
    if (bk.status === "成功") {
      bkHtml = `<span class="status-pill status-pill--ok" title="${_escH(bk.detail || "")}">${t("backup_ok")}</span>`;
    } else if (bk.status === "失败" || bk.status === "未备份") {
      bkHtml = `<span class="status-pill status-pill--warn" title="${_escH(bk.detail || "")}">${t("backup_bad")}</span>`;
    } else if (bk.status === "无任务") {
      bkHtml = `<span style="color:#9ca3af;">${t("backup_no_task")}</span>`;
    } else if (bk.status === "未探测") {
      bkHtml = `<span style="color:#9ca3af;">${t("backup_not_probed")}</span>`;
    } else {
      bkHtml = `<span class="status-pill" title="${_escH(bk.detail || "")}">${_escH(bk.status || "")}</span>`;
    }
    html+=`<tr onclick="showHostDetail('${i.ip}')" title="点击查看详情"><td>${i.ip}</td><td>${name}</td><td>${i.cpu}</td><td>${i.memory}</td><td>${disk}</td><td>${bkHtml}</td><td><span class="${cls}">${statusText}</span></td></tr>`;
  });
  const el = document.getElementById("host-table");
  if (el) el.innerHTML = html;
  if (switchVisibleTable) show("table-host");
}

// ---------- 慢 SQL 列表（异步展示，不阻塞巡检主结果） ----------
let slowSqlTarget = null;

function exportSlowSql(fmt) {
  if (!slowSqlTarget) { alert(t("slowsql_load_first")); return; }
  const t0 = slowSqlTarget;
  const url = `/api/databases/slowsql/export?host=${encodeURIComponent(t0.host)}&port=${encodeURIComponent(t0.port)}&type=${encodeURIComponent(t0.type || "")}&format=${encodeURIComponent(fmt)}&limit=100`;
  window.open(url, "_blank");
}

function _backupCellHtml(bk) {
  if (!bk) return "";
  const tasks = bk.tasks || [];
  const st = tasks.length ? (tasks.find(x => x.status === "成功") ? "成功" : (tasks[0].status || "")) : "";
  const label = st === "成功" ? t("backup_ok") : (st === "失败" || st === "未备份") ? t("backup_bad")
    : (tasks.length ? st : t("backup_no_task"));
  const cls = st === "成功" ? "status-pill status-pill--ok" : (st === "失败" || st === "未备份") ? "status-pill status-pill--warn" : "status-pill";
  const tip = tasks.length ? tasks.map(x => `${x.cron}\n${x.detail || ""}`).join("\n") : "";
  return ` <span class="${cls}" title="${_escH(tip)}">${_escH(label)}</span>`;
}

function showSlowSql(host, port, type) {
  const panel = document.getElementById("slowsql-panel");
  if (!panel) return;
  slowSqlTarget = { host, port, type };
  panel.style.display = "block";
  panel.innerHTML = `<div style="font-weight:600;font-size:13px;color:#374151;">${_escH(t("slowsql_title"))} · ${_escH(host)}:${_escH(port)}</div>
    <div style="color:#6b7280;font-size:12px;margin:4px 0 8px 0;">${_escH(t("slowsql_loading"))}</div>`;
  fetch(`/api/databases/slowsql?host=${encodeURIComponent(host)}&port=${encodeURIComponent(port)}&type=${encodeURIComponent(type || "")}&limit=20`)
    .then(r => r.json())
    .then(d => {
      if (!d || !d.ok) {
        panel.innerHTML = `<div style="font-weight:600;font-size:13px;color:#374151;">${_escH(t("slowsql_title"))} · ${_escH(host)}:${_escH(port)}</div>
          <div style="color:#b91c1c;font-size:12px;margin-top:6px;">${_escH((d && d.error) || t("slowsql_error"))}</div>`;
        return;
      }
      const items = d.items || [];
      if (!items.length) {
        panel.innerHTML = `<div style="font-weight:600;font-size:13px;color:#374151;">${_escH(t("slowsql_title"))} · ${_escH(host)}:${_escH(port)}</div>
          <div style="color:#6b7280;font-size:12px;margin-top:6px;">${_escH(t("slowsql_empty"))}</div>`;
        return;
      }
      const rows = items.map((x, idx) => `<tr>
        <td style="width:40px;">${idx + 1}</td>
        <td style="font-family:monospace;font-size:12px;white-space:pre-wrap;word-break:break-all;">${_escH(x.sql || "")}
          ${x.over_threshold ? `<span class="status-pill status-pill--warn" style="font-size:11px;">${_escH(t("slowsql_over"))}</span>` : ""}</td>
        <td style="width:90px;">${x.count || 0}</td>
        <td style="width:110px;">${(Number(x.total_ms || 0)).toFixed(1)} ms</td>
        <td style="width:100px;">${(Number(x.avg_ms || 0)).toFixed(2)} ms</td>
      </tr>`).join("");
      const thSec = d.slow_query_seconds != null ? d.slow_query_seconds : 3;
      const overCnt = d.over_threshold_count != null ? d.over_threshold_count : items.filter(x => x.over_threshold).length;
      panel.innerHTML = `<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <span style="font-weight:600;font-size:13px;color:#374151;">${_escH(t("slowsql_title"))} · ${_escH(host)}:${_escH(port)}
            <span style="font-weight:400;color:#6b7280;font-size:12px;">(${_escH(d.source || "")} · ${items.length} · ${_escH(t("slowsql_threshold"))} ${thSec}s · ${_escH(t("slowsql_over_count"))} ${overCnt})</span>
          </span>
          <span style="flex:1;"></span>
          <button type="button" class="btn-edit" onclick="exportSlowSql('html')">${_escH(t("slowsql_export_html"))}</button>
          <button type="button" class="btn-edit" onclick="exportSlowSql('xlsx')">${_escH(t("slowsql_export_excel"))}</button>
        </div>
        <div style="max-height:320px;overflow:auto;margin-top:8px;">
          <table class="data-table" style="width:100%;">
            <thead><tr><th>#</th><th>SQL</th><th>${_escH(t("slowsql_col_count"))}</th><th>${_escH(t("slowsql_col_total"))}</th><th>${_escH(t("slowsql_col_avg"))}</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;
    })
    .catch(e => {
      panel.innerHTML = `<div style="color:#b91c1c;font-size:12px;">${_escH(String(e.message || e))}</div>`;
    });
}

// ---------- 安全类巡检（每日安全巡检清单） ----------
function _secPill(st) {
  if (st === "正常") return `<span class="status-pill status-pill--ok">正常</span>`;
  if (st === "警告") return `<span class="status-pill status-pill--warning">警告</span>`;
  if (st === "异常") return `<span class="status-pill status-pill--warn">异常</span>`;
  return `<span class="status-pill">手动</span>`;
}

let securityFilter = "all";
let securityRisk = "all";
let securityData = null;

function setSecurityFilter(f) {
  securityFilter = f;
  renderSecurityResult(securityData);
}

function setSecurityRisk(r) {
  securityRisk = r;
  renderSecurityResult(securityData);
}

function _secItemHtml(it) {
  const meta = [it.dim, (it.risk || "") + "风险", it.auto].filter(Boolean).join(" · ");
  const cls = it.status === "异常" ? "sec-item--bad"
    : (it.status === "警告" ? "sec-item--warn" : (it.status === "正常" ? "sec-item--ok" : ""));
  return `<div class="sec-item ${cls}">
    <div class="sec-item-head">
      <span class="sec-idx">${it.no || ""}</span>
      <span class="sec-name">${_escH(it.name || "")}</span>
      <span class="sec-meta">${_escH(meta)}</span>
      <span class="sec-status">${_secPill(it.status)}</span>
    </div>
    <div class="sec-detail">${_escH(it.detail || "")}</div>
    <details class="sec-more">
      <summary>${_escH(t("security_more"))}</summary>
      <div class="sec-more-body">
        <div><b>${_escH(t("security_target"))}</b>：${_escH(it.component || it.target || "-")}</div>
        <div><b>${_escH(t("security_method"))}</b>：${_escH(it.method || "-")}</div>
        <div><b>${_escH(t("security_criteria"))}</b>：${_escH(it.criteria || "-")}</div>
        <div><b>${_escH(t("security_action"))}</b>：${_escH(it.action || "-")}</div>
      </div>
    </details>
  </div>`;
}

function renderSecurityResult(d) {
  const panel = document.getElementById("security-panel");
  if (!panel) return;
  securityData = d;
  panel.style.display = "block";
  if (!d || !d.items || !d.items.length) {
    panel.innerHTML = `<div class="sec-empty">${_escH(t("security_no_data"))}</div>`;
    return;
  }
  const s = d.summary || {};
  const stats = s.stats || {};
  const match = it => {
    if (securityFilter === "bad" && it.status !== "异常") return false;
    if (securityFilter === "warn" && it.status !== "异常" && it.status !== "警告") return false;
    if (securityRisk !== "all" && (it.risk || "") !== securityRisk) return false;
    return true;
  };
  let html = `<div class="sec-bar">
    <span class="sec-title">${_escH(t("security_title"))}</span>
    <span class="sec-sub">${_escH(d.generated_at || "")}</span>
    <span class="sec-chip sec-chip--total">${_escH(t("security_total"))} ${s.total || 0}</span>
    <span class="sec-chip sec-chip--bad">${_escH(t("security_abnormal"))} ${s.abnormal || 0}</span>
    <span class="sec-chip sec-chip--warn">${_escH(t("security_warn"))} ${s.warn || 0}</span>
    <span class="sec-chip sec-chip--ok">${_escH(t("security_normal"))} ${stats["正常"] || 0}</span>
    <span class="sec-chip sec-chip--total">${_escH(t("security_assets"))} ${(d.assets || []).length}</span>
    <span style="flex:1"></span>
    <button type="button" class="sec-filter ${securityFilter === "all" ? "active" : ""}" onclick="setSecurityFilter('all')">${_escH(t("security_filter_all"))}</button>
    <button type="button" class="sec-filter ${securityFilter === "bad" ? "active" : ""}" onclick="setSecurityFilter('bad')">${_escH(t("security_filter_bad"))}</button>
    <button type="button" class="sec-filter ${securityFilter === "warn" ? "active" : ""}" onclick="setSecurityFilter('warn')">${_escH(t("security_filter_warn"))}</button>
    <span style="width:6px;"></span>
    <button type="button" class="sec-filter ${securityRisk === "all" ? "active" : ""}" onclick="setSecurityRisk('all')">${_escH(t("security_risk_all"))}</button>
    <button type="button" class="sec-filter ${securityRisk === "高" ? "active" : ""}" onclick="setSecurityRisk('高')">${_escH(t("security_risk_high"))}</button>
    <button type="button" class="sec-filter ${securityRisk === "中" ? "active" : ""}" onclick="setSecurityRisk('中')">${_escH(t("security_risk_mid"))}</button>
    <button type="button" class="sec-filter ${securityRisk === "低" ? "active" : ""}" onclick="setSecurityRisk('低')">${_escH(t("security_risk_low"))}</button>
    <button type="button" class="sec-filter" onclick="runSecurityInspection()">${_escH(t("security_rerun"))}</button>
  </div>`;
  let cards = 0;
  const assets = (d.assets && d.assets.length)
    ? d.assets
    : (d.groups || []).map(g => ({ label: g.group, group: g.group, items: g.items || [], total: g.total }));
  for (const a of assets) {
    const items = (a.items || []).filter(match);
    if (!items.length) continue;
    cards++;
    const bad = items.filter(x => x.status === "异常").length;
    const warn = items.filter(x => x.status === "警告").length;
    const ok = items.filter(x => x.status === "正常").length;
    html += `<div class="sec-group">
      <div class="sec-group-head">
        <span class="sec-group-name">${_escH(a.label || a.asset || a.group)}</span>
        <span class="sec-group-sub">${_escH(a.group || "")} · ${_escH(t("security_items"))} ${items.length}/${a.total || items.length}</span>
        <span class="sec-chip sec-chip--bad">${_escH(t("security_abnormal"))} ${bad}</span>
        <span class="sec-chip sec-chip--warn">${_escH(t("security_warn"))} ${warn}</span>
        <span class="sec-chip sec-chip--ok">${_escH(t("security_normal"))} ${ok}</span>
      </div>
      <div class="sec-group-body">${items.map(_secItemHtml).join("")}</div>
    </div>`;
  }
  if (!cards) html += `<div class="sec-empty">${_escH(t("security_empty"))}</div>`;
  panel.innerHTML = html;
}

function runSecurityInspection(opts = {}) {
  const panel = document.getElementById("security-panel");
  if (panel) {
    panel.style.display = "block";
    panel.innerHTML = `<div style="color:#6b7280;font-size:13px;">${_escH(t("security_running"))}</div>`;
  }
  return fetch("/api/security", { method: "POST" })
    .then(r => r.json())
    .then(d => {
      if (!d || !d.ok) {
        if (panel) panel.innerHTML = `<div style="color:#b91c1c;font-size:13px;">${_escH((d && d.error) || t("security_error"))}</div>`;
        return;
      }
      renderSecurityResult(d);
      if (!opts.skipPush) pushReports5003();
      if (!opts.skipStop && inspectionSessionActive) stopInspection(false);
    })
    .catch(e => {
      if (panel) panel.innerHTML = `<div style="color:#b91c1c;font-size:13px;">${_escH(String(e.message || e))}</div>`;
      if (!opts.skipStop && inspectionSessionActive) stopInspection(false);
    });
}

function loadSecurityResult() {
  fetch("/api/security").then(r => r.json()).then(d => {
    if (d && d.has_data) renderSecurityResult(d);
  }).catch(() => { });
}

function loadHosts(showLoadingIndicator = true) {
  if (showLoadingIndicator) {
    showLoading(t("loading_text"));
  }
  fetch("/api/hosts").then(r=>r.json()).then(d=>{
    lastHostData = d || [];
    renderHostTable();
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
    }
  }).catch(err => {
    console.error("Error loading hosts:", err);
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
      alert("加载主机数据失败，请稍后重试");
    }
  });
}

function showHostDetail(ip) {
  const modal = document.getElementById("host-detail-modal");
  const modalBody = document.getElementById("modal-body");
  const modalTitle = document.getElementById("modal-title");
  
  modal.style.display = "flex";
  modalTitle.innerText = `${t("modal_title")} - ${ip}`;
  modalBody.innerHTML = `
    <div style="text-align:center;padding:40px;">
      <div class="loading-spinner"></div>
      <div class="loading-text">${t("loading_text")}</div>
    </div>
  `;
  
  fetch(`/api/host/${ip}/detail`).then(r => r.json()).then(data => {
    if (data.error) {
      modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${data.error}</div>`;
      return;
    }
    
    let html = `
      <div class="detail-section">
        <div class="detail-section-title">${t("detail_ip")}</div>
        <div class="detail-item">
          <div class="detail-label">${t("detail_ip")}:</div>
          <div class="detail-value">${data.ip}</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">${t("detail_cpu")}:</div>
          <div class="detail-value">${data.cpu}%</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">${t("detail_memory")}:</div>
          <div class="detail-value">${data.memory}%</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">${t("detail_disk")}:</div>
          <div class="detail-value">${data.disk}%</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">${t("detail_status")}:</div>
          <div class="detail-value">
            <span class="status-pill ${data.status === "正常" ? "status-pill--ok" : "status-pill--warn"}">
              ${data.status === "正常" ? t("status_normal") : t("status_abnormal")}
            </span>
          </div>
</div>
        </div>
    `;

    // 备份结果
    const bk = data.backup;
    if (bk) {
      const bkStatus = bk.status || "";
      const bkCls = bkStatus === "成功" ? "status-pill--ok"
        : ((bkStatus === "失败" || bkStatus === "未备份") ? "status-pill--warn" : "");
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_backup_title")}</div>
          <div class="detail-item">
            <div class="detail-label">${t("detail_backup_status")}:</div>
            <div class="detail-value"><span class="status-pill ${bkCls}">${_escH(bkStatus || "-")}</span></div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("detail_backup_detail")}:</div>
            <div class="detail-value">${_escH(bk.detail || "-")}</div>
          </div>
          ${bk.tasks && bk.tasks.length ? `<div class="config-table-wrap" style="overflow-x:auto;">
            <table class="data-table">
              <thead><tr><th>${t("detail_backup_task")}</th><th>${t("detail_backup_cron")}</th>
                <th>${t("detail_backup_result")}</th><th>${t("detail_backup_script")}</th></tr></thead>
              <tbody>${bk.tasks.map(tk => `<tr>
                <td>${_escH(tk.name || tk.script || "-")}</td>
                <td>${_escH(tk.cron || "-")}</td>
                <td>${_escH(tk.status || "-")}</td>
                <td>${_escH(tk.script || "-")}</td></tr>`).join("")}</tbody>
            </table></div>` : ""}
        </div>`;
    }

    // 磁盘巡检挂载点
    if (data.disks && data.disks.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_disks_title")}</div>
          <div class="config-table-wrap" style="overflow-x:auto;">
            <table class="data-table">
              <thead><tr>
                <th>${t("detail_disk_mount")}</th>
                <th>${t("detail_disk_size")}</th>
                <th>${t("detail_disk_used")}</th>
                <th>${t("detail_disk_avail")}</th>
                <th>${t("detail_disk_use_pct")}</th>
                <th>${t("detail_disk_watch_state")}</th>
              </tr></thead>
              <tbody>
      `;
      data.disks.forEach(d => {
        const pct = d.use_pct != null ? d.use_pct : "-";
        const ws = d.watch_state;
        const pctClass = ws === "high" ? "status-pill--warn" : "";
        let stateText = "-";
        if (ws === "ok") stateText = currentLang === "zh" ? "正常" : "OK";
        else if (ws === "high") stateText = currentLang === "zh" ? "超阈值" : "Over threshold";
        else if (ws === "missing") stateText = t("detail_disk_state_no_mount");
        const esc = s => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
        html += `<tr><td>${esc(d.mount)}</td><td>${esc(d.size)}</td><td>${esc(d.used)}</td><td>${esc(d.avail)}</td><td class="${pctClass}">${pct}%</td><td class="${pctClass}">${stateText}</td></tr>`;
      });
      html += `</tbody></table></div></div>`;
    }
    
    // 异常告警
    if (data.alerts && data.alerts.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_alerts")}</div>
      `;
      data.alerts.forEach(alert => {
        const alertClass = alert.level === "warning" ? "alert-warning" : "alert-error";
        html += `
          <div class="alert-item ${alertClass}">
            <div>⚠️</div>
            <div>${alert.message}</div>
          </div>
        `;
      });
      html += `</div>`;
    } else {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_alerts")}</div>
          <div style="padding:20px;text-align:center;color:#6b7280;">${t("no_alerts")}</div>
        </div>
      `;
    }
    
    // 最近登录
    if (data.login_info && data.login_info.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_login")}</div>
          <div style="background:#f9fafb;padding:16px;border-radius:8px;font-family:monospace;font-size:13px;max-height:200px;overflow-y:auto;">
      `;
      data.login_info.forEach(login => {
        if (login.trim()) {
          html += `<div style="padding:4px 0;border-bottom:1px solid #e5e7eb;">${login}</div>`;
        }
      });
      html += `</div></div>`;
    } else {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_login")}</div>
          <div style="padding:20px;text-align:center;color:#6b7280;">${t("no_login")}</div>
        </div>
      `;
    }
    
    // 系统信息
    if (data.system_info && Object.keys(data.system_info).length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_system")}</div>
      `;
      if (data.system_info.os) {
        html += `
          <div class="detail-item">
            <div class="detail-label">${t("os")}:</div>
            <div class="detail-value">${data.system_info.os}</div>
          </div>
        `;
      }
      if (data.system_info.uptime) {
        html += `
          <div class="detail-item">
            <div class="detail-label">${t("uptime")}:</div>
            <div class="detail-value">${data.system_info.uptime}</div>
          </div>
        `;
      }
      html += `</div>`;
    }
    
    modalBody.innerHTML = html;
  }).catch(err => {
    console.error("Error loading host detail:", err);
    const errorMsg = currentLang === "zh" ? "加载详情失败" : "Failed to load details";
    modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${t("load_detail_error")}: ${err.message}</div>`;
  });
}

function closeHostDetail() {
  document.getElementById("host-detail-modal").style.display = "none";
}

function showPodDetail(cluster, namespace, name) {
  const modal = document.getElementById("host-detail-modal");
  const modalBody = document.getElementById("modal-body");
  const modalTitle = document.getElementById("modal-title");
  modal.style.display = "flex";
  modalTitle.innerText = `${t("k8s_modal_title")} - ${cluster}/${namespace}/${name}`;
  modalBody.innerHTML = `
    <div style="text-align:center;padding:40px;">
      <div class="loading-spinner"></div>
      <div class="loading-text">${t("loading_text")}</div>
    </div>
  `;
  const q = new URLSearchParams({ cluster, namespace, name });
  fetch(`/api/k8s/pod/detail?${q}`).then(r => r.json()).then(data => {
    if (data.error) {
      modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${data.error}</div>`;
      return;
    }
    let html = `
      <div class="detail-section">
        <div class="detail-section-title">${t("k8s_detail_pod")}</div>
        <div class="detail-item"><div class="detail-label">${t("k8s_detail_cluster")}:</div><div class="detail-value">${(data.cluster||"").replace(/</g,"&lt;")}</div></div>
        <div class="detail-item"><div class="detail-label">${t("k8s_detail_namespace")}:</div><div class="detail-value">${(data.namespace||"").replace(/</g,"&lt;")}</div></div>
        <div class="detail-item"><div class="detail-label">${t("k8s_detail_pod")}:</div><div class="detail-value">${(data.name||"").replace(/</g,"&lt;")}</div></div>
        <div class="detail-item"><div class="detail-label">${t("k8s_detail_phase")}:</div><div class="detail-value">${(data.phase||"").replace(/</g,"&lt;")}</div></div>
      </div>
    `;
    html += `<div class="detail-section"><div class="detail-section-title">${t("k8s_detail_containers")}</div>`;
    if (data.containers && data.containers.length > 0) {
      html += `<div style="overflow-x:auto;"><table class="data-table" style="width:100%;"><thead><tr><th>${t("k8s_detail_container_name")}</th><th>${t("k8s_detail_ready")}</th><th>${t("k8s_detail_restarts")}</th><th>${t("k8s_detail_state")}</th><th>${t("k8s_detail_reason")}</th><th>${t("k8s_detail_message")}</th></tr></thead><tbody>`;
      data.containers.forEach(c => {
        const hasIssue = !c.ready || (c.restart_count || 0) >= 1 || c.state !== "Running" || c.reason || c.message || c.last_reason || c.last_message;
        let reasonParts = [c.reason, c.message, c.last_reason ? t("k8s_detail_last_exit") + ": " + c.last_reason : "", c.last_message];
        if (c.restart_days_ago != null && c.restart_count >= 1) {
          const threshold = c.restart_abnormal_days != null ? c.restart_abnormal_days : 3;
          const restartNote = c.restart_days_ago < threshold
            ? t("k8s_restarted_within_days").replace("{0}", threshold)
            : t("k8s_restarted_days_ago").replace("{0}", c.restart_days_ago);
          reasonParts.push(restartNote);
        } else if (c.restart_note) {
          reasonParts.push(c.restart_note);
        }
        const reasonText = reasonParts.filter(Boolean).join(" | ");
        html += `<tr class="${hasIssue ? "status-pill--warn" : ""}"><td>${(c.name||"").replace(/</g,"&lt;")}</td><td>${c.ready ? "✓" : "✗"}</td><td>${c.restart_count || 0}</td><td>${(c.state||"").replace(/</g,"&lt;")}</td><td>${(c.reason||"").replace(/</g,"&lt;")}</td><td style="max-width:240px;word-break:break-all;">${(reasonText||"-").replace(/</g,"&lt;")}</td></tr>`;
      });
      html += `</tbody></table></div>`;
    } else {
      html += `<div style="padding:20px;text-align:center;color:#6b7280;">${t("config_empty")}</div>`;
    }
    html += `</div>`;
    if (data.events && data.events.length > 0) {
      html += `<div class="detail-section"><div class="detail-section-title">${t("k8s_detail_events")}</div><div style="background:#f9fafb;padding:16px;border-radius:8px;font-size:13px;max-height:220px;overflow-y:auto;">`;
      data.events.forEach(ev => {
        const warn = (ev.type || "").toLowerCase() === "warning";
        html += `<div class="alert-item ${warn ? "alert-warning" : ""}" style="margin-bottom:8px;"><span>${(ev.type||"").replace(/</g,"&lt;")}</span> <strong>${(ev.reason||"").replace(/</g,"&lt;")}</strong> ${(ev.count||0)} - ${(ev.message||"").replace(/</g,"&lt;")} <span style="color:#6b7280;">${(ev.last_timestamp||"").replace(/</g,"&lt;")}</span></div>`;
      });
      html += `</div></div>`;
    } else {
      html += `<div class="detail-section"><div class="detail-section-title">${t("k8s_detail_events")}</div><div style="padding:20px;text-align:center;color:#6b7280;">${t("k8s_detail_no_issues")}</div></div>`;
    }
    modalBody.innerHTML = html;
  }).catch(err => {
    modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${t("load_detail_error")}: ${err.message}</div>`;
  });
}

function showDatabaseDetail(host, port) {
  const modal = document.getElementById("host-detail-modal");
  const modalBody = document.getElementById("modal-body");
  const modalTitle = document.getElementById("modal-title");
  
  modal.style.display = "flex";
  modalTitle.innerText = `${t("db_modal_title")} - ${host}:${port}`;
  modalBody.innerHTML = `
    <div style="text-align:center;padding:40px;">
      <div class="loading-spinner"></div>
      <div class="loading-text">${t("loading_text")}</div>
    </div>
  `;
  
  fetch(`/api/database/${host}/${port}/detail`).then(r => r.json()).then(data => {
    if (data.error) {
      modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${data.error}</div>`;
      return;
    }
    
    let html = "";
    if (data.type === "redis") {
      const memText = data.redis_used_memory_mb ? `${data.redis_used_memory_mb} MB` : "-";
      const uptimeText = data.redis_uptime_seconds ? `${data.redis_uptime_seconds} ${t("unit_second")} (${data.redis_uptime_days} ${t("unit_day")})` : "-";
      html = `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_detail_host")}</div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_host")}:</div>
            <div class="detail-value">${data.host}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_port")}:</div>
            <div class="detail-value">${data.port}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_type")}:</div>
            <div class="detail-value">${data.type}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_redis_version")}:</div>
            <div class="detail-value">${data.redis_version || "-"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_redis_role")}:</div>
            <div class="detail-value">${data.redis_role || "-"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_redis_memory")}:</div>
            <div class="detail-value">${memText}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_redis_uptime")}:</div>
            <div class="detail-value">${uptimeText}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_conn_usage")}:</div>
            <div class="detail-value">${(data.connection_usage !== undefined && data.connection_usage !== null) ? data.connection_usage + "%" : "0%"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_cache_hit")}:</div>
            <div class="detail-value">${(data.cache_hit_rate !== undefined && data.cache_hit_rate !== null) ? data.cache_hit_rate.toFixed(2) + "%" : "0%"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_curr_conn")}:</div>
            <div class="detail-value">${(data.current_connections !== undefined && data.current_connections !== null) ? data.current_connections : 0}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_db_count")}:</div>
            <div class="detail-value">${data.database_count || 0}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("detail_status")}:</div>
            <div class="detail-value">
              <span class="status-pill ${data.status === "正常" ? "status-pill--ok" : "status-pill--warn"}">
                ${data.status === "正常" ? t("status_normal") : t("status_abnormal")}
              </span>
            </div>
          </div>
        </div>
      `;
    } else {
      html = `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_detail_host")}</div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_host")}:</div>
            <div class="detail-value">${data.host}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_port")}:</div>
            <div class="detail-value">${data.port}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_type")}:</div>
            <div class="detail-value">${data.type}</div>
          </div>
          ${data.type === "mysql" ? `
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_db_count")}:</div>
            <div class="detail-value">${data.database_count || 0}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_disk_size")}:</div>
            <div class="detail-value">${(data.db_disk_size_gb !== undefined && data.db_disk_size_gb !== null && data.db_disk_size_gb > 0) ? data.db_disk_size_gb.toFixed(2) + " GB" : "无法获取"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_conn_usage")}:</div>
            <div class="detail-value">${(data.connection_usage !== undefined && data.connection_usage !== null) ? data.connection_usage + "%" : "0%"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_slow_queries")}:</div>
            <div class="detail-value">${(data.slow_queries !== undefined && data.slow_queries !== null) ? data.slow_queries : 0}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_cache_hit")}:</div>
            <div class="detail-value">${(data.cache_hit_rate !== undefined && data.cache_hit_rate !== null) ? data.cache_hit_rate.toFixed(2) + "%" : "0%"}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_max_conn")}:</div>
            <div class="detail-value">${(data.max_connections !== undefined && data.max_connections !== null) ? data.max_connections : 0}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_curr_conn")}:</div>
            <div class="detail-value">${(data.current_connections !== undefined && data.current_connections !== null) ? data.current_connections : 0}</div>
          </div>
          ` : `
          <div class="detail-item">
            <div class="detail-label">${t("db_detail_metrics_note")}:</div>
            <div class="detail-value" style="color:#6b7280;">${_escH(t("db_detail_metrics_note_text"))}</div>
          </div>
          `}
          <div class="detail-item">
            <div class="detail-label">${t("detail_status")}:</div>
            <div class="detail-value">
              <span class="status-pill ${data.status === "正常" ? "status-pill--ok" : "status-pill--warn"}">
                ${data.status === "正常" ? t("status_normal") : t("status_abnormal")}
              </span>
            </div>
          </div>
        </div>
      `;
    }
    
    // 当前阈值
    if (data.thresholds && data.type !== "redis") {
      const thresholds = data.thresholds;
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_thresholds")}</div>
          <div class="detail-item">
            <div class="detail-label">${t("db_threshold_max_conn")}:</div>
            <div class="detail-value">${thresholds.max_connections || 90}%</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_threshold_cache_hit")}:</div>
            <div class="detail-value">${thresholds.cache_hit_rate || 70}%</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_threshold_conn_timeout")}:</div>
            <div class="detail-value">${thresholds.connection_timeout || 5} ${t("unit_second")}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">${t("db_threshold_slow_query")}:</div>
            <div class="detail-value">${thresholds.slow_query_time || 3} ${t("unit_second")}</div>
          </div>
        </div>
      `;
    }
    
    // 异常告警
    if (data.alerts && data.alerts.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_alerts")}</div>
      `;
      data.alerts.forEach(alert => {
        const alertClass = alert.level === "warning" ? "alert-warning" : 
                          alert.level === "error" ? "alert-error" : "alert-warning";
        html += `
          <div class="alert-item ${alertClass}">
            <div>⚠️</div>
            <div>${alert.message}</div>
          </div>
        `;
      });
      html += `</div>`;
    } else {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("detail_alerts")}</div>
          <div style="padding:20px;text-align:center;color:#6b7280;">${t("no_alerts")}</div>
        </div>
      `;
    }
    
    // 数据库列表
    if (data.databases && data.databases.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_detail_db_list")}</div>
          <div style="background:#f9fafb;padding:16px;border-radius:8px;max-height:200px;overflow-y:auto;">
      `;
      data.databases.forEach(db => {
        html += `<div style="padding:4px 0;border-bottom:1px solid #e5e7eb;">${db}</div>`;
      });
      if (data.database_count > 10) {
        html += `<div style="padding:8px 0;color:#6b7280;font-size:12px;">... 还有 ${data.database_count - 10} 个数据库</div>`;
      }
      html += `</div></div>`;
    }
    
    // 深度巡检项（性能 / 锁 / 主从 / 安全 / 版本基线等）
    const deepItems = data.deep_items || [];
    if (deepItems.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_detail_deep_title")}</div>
          <table class="data-table" style="width:100%;">
            <thead><tr>
              <th style="width:32%;">${t("db_detail_deep_item")}</th>
              <th style="width:72px;">${t("db_detail_deep_result")}</th>
              <th>${t("db_detail_deep_detail")}</th>
            </tr></thead>
            <tbody>
              ${deepItems.map(it => `<tr>
                <td>${_escH(it.name || "")}</td>
                <td>${_statusPill(it.status)}</td>
                <td style="font-size:12px;color:#4b5563;white-space:pre-wrap;">${_escH(it.detail || "-")}</td>
              </tr>`).join("")}
            </tbody>
          </table>
        </div>`;
    }

    // 处理建议
    if (data.suggestions && data.suggestions.length > 0) {
      html += `
        <div class="detail-section">
          <div class="detail-section-title">${t("db_suggestions")}</div>
      `;
      data.suggestions.forEach(suggestion => {
        html += `
          <div style="background:#f9fafb;padding:16px;border-radius:8px;margin-bottom:12px;border-left:4px solid #3b82f6;">
            <div style="font-weight:600;color:#111827;margin-bottom:8px;">${suggestion.issue}</div>
            <div style="color:#6b7280;font-size:13px;line-height:1.6;">${suggestion.suggestion}</div>
          </div>
        `;
      });
      html += `</div>`;
    }
    
    modalBody.innerHTML = html;
  }).catch(err => {
    console.error("Error loading database detail:", err);
    modalBody.innerHTML = `<div style="padding:40px;text-align:center;color:#ef4444;">${t("load_detail_error")}: ${err.message}</div>`;
  });
}

// 点击遮罩层关闭弹窗，并预加载阈值供主机详情磁盘表使用
document.addEventListener("DOMContentLoaded", () => {
  const modal = document.getElementById("host-detail-modal");
  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) {
        closeHostDetail();
      }
    });
  }
  fetch("/api/config/thresholds").then(r => r.json()).then(d => {
    window._thresholds = { cpu: d.cpu, memory: d.memory, disk: d.disk };
  }).catch(() => {});
  if (typeof loadSecurityResult === "function") loadSecurityResult();
});

function renderMiddlewareTable(switchVisibleTable = true) {
  const d = lastMiddlewareData;
  if (!d || !Array.isArray(d)) return;
  const abnormalFirst = statusSortMiddleware === "abnormal_first";
  const sorted = d.slice().sort((a, b) => {
    const aAb = a.status === "异常";
    const bAb = b.status === "异常";
    if (aAb === bAb) return 0;
    return abnormalFirst ? (bAb ? 1 : -1) : (aAb ? 1 : -1);
  });
  const sortIcon = abnormalFirst ? "↓" : "↑";
  let html = `<tr>
    <th>${t("th_mw_ip")}</th>
    <th>${t("th_mw_name")}</th>
    <th>${t("th_mw_port")}</th>
    <th class="sortable sort-by-status" onclick="toggleStatusSort('middleware')" title="${t("status_sort_tip")}">${t("th_mw_status")} <span class="sort-arrow">${sortIcon}</span></th>
  </tr>`;
  sorted.forEach(i=>{
    const statusText = i.status === "正常" ? t("status_normal") : i.status === "异常" ? t("status_abnormal") : i.status;
    const name = i.name || "-";
    const cls = i.status === "正常" ? "status-pill status-pill--ok" : i.status === "异常" ? "status-pill status-pill--warn" : "status-pill";
    html+=`<tr><td>${i.ip}</td><td>${name}</td><td>${i.port}</td><td><span class="${cls}">${statusText}</span></td></tr>`;
  });
  const el = document.getElementById("middleware-table");
  if (el) el.innerHTML = html;
  if (switchVisibleTable) show("table-middleware");
}

function loadMiddleware(showLoadingIndicator = false) {
  if (showLoadingIndicator) {
    showLoading(t("loading_text"));
  }
  fetch("/api/middleware").then(r=>r.json()).then(d=>{
    lastMiddlewareData = d || [];
    renderMiddlewareTable();
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
    }
  }).catch(err => {
    console.error("Error loading middleware:", err);
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
      alert(currentLang === "zh" ? "加载中间件数据失败，请稍后重试" : "Failed to load middleware data");
    }
  });
}

function _k8sIsAbnormal(i) {
  // 近 N 天内有容器重启则异常（N 为配置 restart_abnormal_days，后端字段 restarted_today）
  return i.status !== "Running" || i.restarted_today === true;
}

function renderK8sTable(switchVisibleTable = true) {
  const d = lastK8sData;
  if (!d || !Array.isArray(d)) return;
  const abnormalFirst = statusSortK8s === "abnormal_first";
  const sorted = d.slice().sort((a, b) => {
    const aAb = _k8sIsAbnormal(a);
    const bAb = _k8sIsAbnormal(b);
    if (aAb === bAb) return 0;
    return abnormalFirst ? (bAb ? 1 : -1) : (aAb ? 1 : -1);
  });
  const sortIcon = abnormalFirst ? "↓" : "↑";
  let html = `<tr>
    <th>${t("th_k8s_cluster")}</th>
    <th>${t("th_k8s_ns")}</th>
    <th>${t("th_k8s_pod")}</th>
    <th class="sortable sort-by-status" onclick="toggleStatusSort('k8s')" title="${t("status_sort_tip")}">${t("th_k8s_status")} <span class="sort-arrow">${sortIcon}</span></th>
    <th>${t("th_k8s_restarts")}</th>
  </tr>`;
  sorted.forEach(i=>{
    const restarts = parseInt(i.restart_count, 10) || 0;
    const isAbnormal = _k8sIsAbnormal(i);
    const statusText = isAbnormal ? t("status_abnormal") : t("status_normal");
    const cls = isAbnormal ? "status-pill status-pill--warn" : "status-pill status-pill--ok";
    const days = i.restart_abnormal_days;
    const restartNote = (i.restarted_today && days != null) ? t("k8s_restarted_within_days").replace("{0}", days) : "";
    const statusCell = restartNote
      ? `<span class="${cls}">${statusText}</span><br><small style="color:#b91c1c;">${restartNote.replace(/</g,"&lt;")}</small>`
      : `<span class="${cls}">${statusText}</span>`;
    const cluster = (i.cluster || "").replace(/</g, "&lt;");
    const clusterEsc = (i.cluster || "").replace(/'/g, "\\'");
    const nsEsc = (i.namespace || "").replace(/'/g, "\\'");
    const nameEsc = (i.name || "").replace(/'/g, "\\'");
    html+=`<tr onclick="showPodDetail('${clusterEsc}','${nsEsc}','${nameEsc}')" title="${currentLang==='zh'?'点击查看详情':'Click to view details'}"><td>${cluster}</td><td>${i.namespace}</td><td>${i.name}</td><td>${statusCell}</td><td>${restarts}</td></tr>`;
  });
  const el = document.getElementById("k8s-table");
  if (el) el.innerHTML = html;
  if (switchVisibleTable) show("table-k8s");
}

function loadK8s(showLoadingIndicator = false) {
  if (showLoadingIndicator) {
    showLoading(t("loading_text"));
  }
  fetch("/api/k8s").then(r=>r.json()).then(d=>{
    lastK8sData = d || [];
    renderK8sTable();
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
    }
  }).catch(err => {
    console.error("Error loading K8s:", err);
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
      alert(currentLang === "zh" ? "加载K8S数据失败，请稍后重试" : "Failed to load K8S data");
    }
  });
}

function renderDatabaseTable(switchVisibleTable = true) {
  const d = lastDatabaseData;
  if (!d || !Array.isArray(d)) return;
  const abnormalFirst = statusSortDatabase === "abnormal_first";
  const sorted = d.slice().sort((a, b) => {
    const aAb = a.status === "异常";
    const bAb = b.status === "异常";
    if (aAb === bAb) return 0;
    return abnormalFirst ? (bAb ? 1 : -1) : (aAb ? 1 : -1);
  });
  const sortIcon = abnormalFirst ? "↓" : "↑";
  let html = `<tr>
    <th>${t("th_db_host")}</th>
    <th>${t("th_db_port")}</th>
    <th>${t("th_db_type")}</th>
    <th>${t("th_db_count")}</th>
    <th>${t("th_db_size")}</th>
    <th>${t("th_db_deep")}</th>
    <th>${t("th_db_slow")}</th>
    <th class="sortable sort-by-status" onclick="toggleStatusSort('database')" title="${t("status_sort_tip")}">${t("th_db_status")} <span class="sort-arrow">${sortIcon}</span></th>
  </tr>`;
  if (sorted.length === 0) {
    html += `<tr><td colspan="8" style="text-align:center;padding:40px;color:#6b7280;">${t("empty_table_msg")}</td></tr>`;
  } else {
    sorted.forEach(i=>{
      const statusText = i.status === "正常" ? t("status_normal")
        : (i.status === "警告" ? t("status_warning") : t("status_abnormal"));
      const cls = i.status === "正常" ? "status-pill status-pill--ok"
        : (i.status === "警告" ? "status-pill status-pill--warning" : "status-pill status-pill--warn");
      const diskSize = (i.db_disk_size_gb !== undefined && i.db_disk_size_gb !== null && i.db_disk_size_gb > 0) ? i.db_disk_size_gb.toFixed(2) : "-";
      const deep = Array.isArray(i.deep_items) ? i.deep_items : [];
      const deepHtml = deep.length
        ? deep.map(x => `<div style="margin:1px 0;">${_statusPill(x.status)} <span title="${_escH(x.detail || "")}">${_escH(x.name)}</span></div>`).join("")
        : `<span style="color:#9ca3af;">-</span>`;
      html+=`<tr onclick="showDatabaseDetail('${i.host}', '${i.port}')" title="点击查看详情"><td>${i.host}</td><td>${i.port}</td><td>${i.type}</td><td>${i.database_count || 0}</td><td>${diskSize}</td><td style="max-width:320px;">${deepHtml}</td><td><button type="button" class="btn-edit" onclick="event.stopPropagation();showSlowSql('${i.host}', '${i.port}', '${i.type}')">${t("th_db_slow_btn")}</button></td><td><span class="${cls}">${statusText}</span></td></tr>`;
    });
  }
  const el = document.getElementById("database-table");
  if (el) el.innerHTML = html;
  if (switchVisibleTable) show("table-database");
}

function loadDatabases(showLoadingIndicator = false) {
  if (showLoadingIndicator) {
    showLoading(t("loading_text"));
  }
  fetch("/api/databases").then(r=>r.json()).then(d=>{
    lastDatabaseData = d || [];
    renderDatabaseTable();
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
    }
  }).catch(err => {
    console.error("Error loading databases:", err);
    if (showLoadingIndicator) {
      hideLoading();
      stopInspection();
      notifyDingtalkIfEnabled();
      alert(currentLang === "zh" ? "加载数据库数据失败，请稍后重试" : "Failed to load database data");
    }
  });
}

function exportReport(format) {
  if (format !== "html" && format !== "xlsx") return;
  const overlay = document.getElementById("export-overlay");
  const textEl = document.getElementById("export-loading-text");
  if (overlay) overlay.style.display = "flex";
  if (textEl) textEl.innerText = currentLang === "zh" ? "正在导出中..." : "Exporting...";
  const url = "/api/export/report?format=" + format + "&lang=" + (currentLang === "en" ? "en" : "zh");
  const ext = format === "html" ? "html" : "xlsx";
  const mime = format === "html" ? "text/html;charset=utf-8" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  fetch(url).then(r => {
    if (!r.ok) throw new Error(r.statusText);
    return r.blob();
  }).then(blob => {
    const u = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = u;
    a.download = "inspection_report." + ext;
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(u);
  }).catch(e => {
    if (currentLang === "zh") alert("导出失败: " + e.message);
    else alert("Export failed: " + e.message);
  }).finally(() => {
    if (overlay) overlay.style.display = "none";
  });
}

function startInspection() {
  console.log("startInspection被调用，inspectionSessionActive:", inspectionSessionActive);
  if (inspectionSessionActive) {
    console.log("检测到已有巡检在运行，先停止并重新开始");
    stopInspection(true);
    setTimeout(() => {
      doStartInspection();
    }, 100);
    return;
  }
  doStartInspection();
}

/** 一次拉取 summary + 主机 + 中间件 + K8S + 数据库，完成后各 Tab 均可直接查看缓存数据 */
function runFullInspection(opts = {}) {
  const myGen = ++fullInspectionGeneration;
  showLoading(t("loading_text"));
  const fetchJson = (url) =>
    fetch(url).then((r) => {
      if (!r.ok) throw new Error(r.statusText);
      return r.json();
    });
  return Promise.allSettled([
    fetchJson("/api/summary"),
    fetchJson("/api/hosts"),
    fetchJson("/api/middleware"),
    fetchJson("/api/k8s"),
    fetchJson("/api/databases"),
    Promise.resolve([]), // 组件深度巡检已移至「深度巡检」按钮，开始巡检保持原有内容
  ])
    .then((results) => {
      if (myGen !== fullInspectionGeneration) return;
      const [summaryR, hostsR, mwR, k8sR, dbR, compR] = results;
      if (summaryR.status === "fulfilled" && summaryR.value) {
        applySummaryData(summaryR.value);
      } else if (summaryR.status === "rejected") {
        console.error("Summary fetch failed:", summaryR.reason);
      }
      lastHostData =
        hostsR.status === "fulfilled" && Array.isArray(hostsR.value) ? hostsR.value : [];
      if (hostsR.status === "rejected") console.error("Hosts fetch failed:", hostsR.reason);
      lastMiddlewareData =
        mwR.status === "fulfilled" && Array.isArray(mwR.value) ? mwR.value : [];
      if (mwR.status === "rejected") console.error("Middleware fetch failed:", mwR.reason);
      lastK8sData =
        k8sR.status === "fulfilled" && Array.isArray(k8sR.value) ? k8sR.value : [];
      if (k8sR.status === "rejected") console.error("K8s fetch failed:", k8sR.reason);
      lastDatabaseData =
        dbR.status === "fulfilled" && Array.isArray(dbR.value) ? dbR.value : [];
      if (dbR.status === "rejected") console.error("Databases fetch failed:", dbR.reason);
      lastComponentData =
        compR.status === "fulfilled" && Array.isArray(compR.value) ? compR.value : [];
      if (compR.status === "rejected") console.error("Components fetch failed:", compR.reason);

      renderHostTable(false);
      renderMiddlewareTable(false);
      renderK8sTable(false);
      renderDatabaseTable(false);
      renderComponentTable(false);

      const activeTab = document.querySelector(".tab-btn--active");
      if (activeTab) {
        const tabId = activeTab.id;
        if (tabId === "tab-host") show("table-host");
        else if (tabId === "tab-middleware") show("table-middleware");
        else if (tabId === "tab-k8s") show("table-k8s");
        else if (tabId === "tab-database") show("table-database");
      } else {
        show("table-host");
      }

      hasInspectionData = true;
      hideLoading();
      if (!opts.skipStop) stopInspection(false);
      if (!opts.skipPush) {
        notifyDingtalkIfEnabled();
        pushReports5003();
      }
      if (isChartView) {
        loadCharts(false);
      }
    })
    .catch((err) => {
      console.error("runFullInspection:", err);
      if (myGen !== fullInspectionGeneration) return;
      hideLoading();
      if (!opts.skipStop) stopInspection(false);
      alert(
        currentLang === "zh"
          ? "巡检请求异常，请稍后重试"
          : "Inspection error, please try again"
      );
    });
}

function doStartInspection() {
  if (inspectionSessionActive) {
    console.warn("巡检已在运行，忽略重复启动");
    return;
  }
  inspectionSessionActive = true;

  // 显示状态
  const statusEl = document.getElementById("inspection-status");
  const indicatorEl = document.getElementById("status-indicator");
  const statusTextEl = document.getElementById("status-text");
  const btnStart = document.getElementById("btn-start-inspect");
  const btnStop = document.getElementById("btn-stop-inspect");

  if (statusEl) statusEl.style.display = "flex";
  if (indicatorEl) indicatorEl.classList.add("active");
  if (statusTextEl) statusTextEl.innerText = t("status_inspecting");
  if (btnStart) btnStart.style.display = "none";
  if (btnStop) btnStop.style.display = "inline-block";

  const modeEls = Array.from(document.querySelectorAll('input[name="inspect-mode"]:checked'));
  const modes = modeEls.length ? modeEls.map(e => e.value) : ["normal"];
  const opts = { skipPush: true, skipStop: true };
  const tasks = [];
  if (modes.indexOf("normal") >= 0) tasks.push(runFullInspection(opts));
  if (modes.indexOf("deep") >= 0) tasks.push(runDeepInspectionCore(opts));
  if (modes.indexOf("security") >= 0) tasks.push(runSecurityInspection(opts));
  const guardTimer = setTimeout(() => {
    if (inspectionSessionActive) {
      console.warn("巡检超时保护：5 分钟未结束，强制恢复按钮状态");
      stopInspection(false);
    }
  }, 300000);
  Promise.allSettled(tasks).then(() => {
    if (modes.indexOf("normal") >= 0) notifyDingtalkIfEnabled();
    pushReports5003();
  }).finally(() => {
    clearTimeout(guardTimer);
    stopInspection(false);
  });

  // 定时刷新已禁用，不再自动刷新
  // inspectionInterval = setInterval(() => {
  //   // 每次刷新前检查按钮状态，确保停止按钮可见
  //   const btnStop = document.getElementById("btn-stop-inspect");
  //   const btnStart = document.getElementById("btn-start-inspect");
  //   if (btnStop && inspectionInterval) {
  //     btnStop.style.display = "inline-block";
  //     btnStop.disabled = false;
  //   }
  //   if (btnStart) {
  //     btnStart.style.display = "none";
  //   }
  //   refreshData(); // 静默刷新
  // }, inspectionIntervalTime);
  
  // console.log("巡检已开始，每", inspectionIntervalTime / 1000, "秒刷新一次，定时器ID:", inspectionInterval);
}

function stopInspection(invalidatePendingRun = false) {
  if (invalidatePendingRun) {
    fullInspectionGeneration++;
  }
  inspectionSessionActive = false;
  console.log("stopInspection被调用，当前inspectionInterval:", inspectionInterval);

  // 清除定时器（多次清除确保完全停止）
  let cleared = false;
  if (inspectionInterval) {
    try {
      clearInterval(inspectionInterval);
      cleared = true;
      console.log("定时器已清除，ID:", inspectionInterval);
    } catch (e) {
      console.error("清除定时器时出错:", e);
    }
    inspectionInterval = null;
  } else {
    console.log("没有活动的定时器需要清除");
  }
  
  // 强制设置为null，防止残留
  inspectionInterval = null;
  
  // 隐藏状态
  const statusEl = document.getElementById("inspection-status");
  const indicatorEl = document.getElementById("status-indicator");
  if (statusEl) {
    statusEl.style.display = "none";
  }
  if (indicatorEl) {
    indicatorEl.classList.remove("active");
  }
  
  // 切换按钮（确保状态正确）
  const btnStart = document.getElementById("btn-start-inspect");
  const btnStop = document.getElementById("btn-stop-inspect");
  if (btnStart) {
    btnStart.style.display = "inline-block";
    btnStart.disabled = false;
  }
  if (btnStop) {
    btnStop.style.display = "none";
    btnStop.disabled = false;
  }
  
  // 隐藏加载提示（如果还在显示）
  hideLoading();
  
  console.log("巡检已停止，定时器清除状态:", cleared);
}

function refreshData() {
  loadSummary();
  if (isChartView) {
    loadCharts(false);
  } else if (hasInspectionData) {
    loadHosts(false);
    loadMiddleware(false);
    loadK8s(false);
    loadDatabases(false);
  } else {
    const activeTab = document.querySelector(".tab-btn--active");
    if (activeTab) {
      const tabId = activeTab.id;
      if (tabId === "tab-host") {
        loadHosts(false);
      } else if (tabId === "tab-middleware") {
        loadMiddleware(false);
      } else if (tabId === "tab-k8s") {
        loadK8s(false);
      } else if (tabId === "tab-database") {
        loadDatabases(false);
      }
    }
  }
}

// ---------- 配置管理 ----------
function applyDashboardTitle(title) {
  const t = (title || "").trim() || (currentLang === "zh" ? "运维巡检仪表盘" : "IOC Inspection Dashboard");
  document.title = t;
  const el = document.getElementById("dashboard-title");
  if (el) el.textContent = t;
}

function saveDashboardTitle() {
  const input = document.getElementById("cfg-dashboard-title");
  const title = (input && input.value) ? input.value.trim() : "";
  fetch("/api/config/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dashboard_title: title || "运维巡检仪表盘" })
  }).then(r => r.json()).then(data => {
    if (data.ok) {
      applyDashboardTitle(title || "运维巡检仪表盘");
      alert(currentLang === "zh" ? "保存成功" : "Saved");
    } else {
      alert(data.error || (currentLang === "zh" ? "保存失败" : "Save failed"));
    }
  }).catch(e => alert(e.message));
}

function openConfigManage() {
  const modal = document.getElementById("config-manage-modal");
  if (modal) {
    modal.style.display = "flex";
    fetch("/api/config/settings").then(r => r.json()).then(s => {
      const input = document.getElementById("cfg-dashboard-title");
      if (input) input.value = s.dashboard_title || "";
    }).catch(() => {});
    loadConfigHosts();
    loadConfigMiddleware();
    loadConfigDatabases();
    loadConfigK8s();
    loadConfigComponents();
  }
}

function switchConfigTab(tabName) {
  document.querySelectorAll(".config-tab-btn").forEach(b => {
    b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
  });
  document.querySelectorAll(".config-tab-panel").forEach(p => {
    p.style.display = p.id === "config-tab-" + tabName ? "block" : "none";
  });
  if (tabName === "patrol" || tabName === "alerts" || tabName === "schedule") {
    loadScheduleConfig();
    loadDingtalkConfig();
    loadAlertWebhookConfig();
  }
  if (tabName === "thresholds") loadThresholdsConfig();
  if (tabName === "middleware") { loadConfigMiddleware(); loadConfigComponents(); }
  if (tabName === "components") loadConfigComponents();
}

function closeConfigManage() {
  const modal = document.getElementById("config-manage-modal");
  if (modal) modal.style.display = "none";
}

function openResetConfigModal() {
  document.querySelectorAll(".reset-check-item").forEach(cb => { cb.checked = false; });
  const all = document.getElementById("reset-check-all");
  if (all) all.checked = false;
  const modal = document.getElementById("reset-config-modal");
  if (modal) modal.style.display = "flex";
}

function closeResetConfigModal() {
  const modal = document.getElementById("reset-config-modal");
  if (modal) modal.style.display = "none";
}

function toggleResetCheckAll() {
  const all = document.getElementById("reset-check-all");
  const check = all && all.checked;
  document.querySelectorAll(".reset-check-item").forEach(cb => { cb.checked = check; });
}

function confirmResetConfig() {
  const hosts = document.getElementById("reset-check-hosts") && document.getElementById("reset-check-hosts").checked;
  const middleware = document.getElementById("reset-check-middleware") && document.getElementById("reset-check-middleware").checked;
  const k8s = document.getElementById("reset-check-k8s") && document.getElementById("reset-check-k8s").checked;
  const databases = document.getElementById("reset-check-databases") && document.getElementById("reset-check-databases").checked;
  const components = document.getElementById("reset-check-components") && document.getElementById("reset-check-components").checked;
  if (!hosts && !middleware && !k8s && !databases && !components) {
    alert(currentLang === "zh" ? "请至少选择一项要重置的配置" : "Please select at least one item to reset");
    return;
  }
  if (!confirm(currentLang === "zh" ? "确定重置所选配置？此操作不可恢复。" : "Reset selected configuration? This cannot be undone.")) return;
  fetch("/api/config/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ hosts, middleware, k8s, databases, components })
  }).then(r => r.json()).then(data => {
    if (data.ok) {
      closeResetConfigModal();
      loadConfigHosts();
      loadConfigMiddleware();
      loadConfigDatabases();
      loadConfigK8s();
      loadConfigComponents();
      alert(currentLang === "zh" ? "重置成功" : "Reset done");
    } else {
      alert(data.error || (currentLang === "zh" ? "重置失败" : "Reset failed"));
    }
  }).catch(e => {
    alert(e.message);
  });
}

function loadDingtalkConfig() {
  fetch("/api/config/dingtalk").then(r => r.json()).then(d => {
    const el = id => document.getElementById(id);
    if (el("cfg-dingtalk-enabled")) el("cfg-dingtalk-enabled").checked = !!d.enabled;
    if (el("cfg-dingtalk-webhook")) el("cfg-dingtalk-webhook").value = d.webhook_url || "";
    if (el("cfg-dingtalk-secret")) el("cfg-dingtalk-secret").value = d.secret || "";
    if (el("cfg-dingtalk-at-all")) el("cfg-dingtalk-at-all").checked = !!d.at_all;
    if (el("cfg-dingtalk-at-mobiles")) el("cfg-dingtalk-at-mobiles").value = d.at_mobiles_str || (Array.isArray(d.at_mobiles) ? d.at_mobiles.join(",") : "") || "";
    if (el("cfg-dingtalk-report-link")) el("cfg-dingtalk-report-link").value = d.report_view_base_url || "http://<RECEIVER_HOST>:<RECEIVER_PORT>";
  }).catch(e => console.error(e));
}

function notifyDingtalkIfEnabled() {
  fetch("/api/dingtalk/notify", { method: "POST" }).catch(() => {});
}

function loadAlertWebhookConfig() {
  fetch("/api/config/alert_webhook").then(r => r.json()).then(d => {
    const el = id => document.getElementById(id);
    if (el("cfg-aw-enabled")) el("cfg-aw-enabled").checked = !!d.enabled;
    if (el("cfg-aw-url")) el("cfg-aw-url").value = d.url || "";
    if (el("cfg-aw-alert-type")) el("cfg-aw-alert-type").value = d.alert_type || "";
    if (el("cfg-aw-title")) el("cfg-aw-title").value = d.title || "";
    try {
      if (el("cfg-aw-headers")) el("cfg-aw-headers").value = JSON.stringify(d.headers && typeof d.headers === "object" ? d.headers : {}, null, 2);
    } catch (e) {
      if (el("cfg-aw-headers")) el("cfg-aw-headers").value = "{}";
    }
    try {
      if (el("cfg-aw-payload-extra")) el("cfg-aw-payload-extra").value = JSON.stringify(d.payload_extra && typeof d.payload_extra === "object" ? d.payload_extra : {}, null, 2);
    } catch (e) {
      if (el("cfg-aw-payload-extra")) el("cfg-aw-payload-extra").value = "{}";
    }
    if (el("cfg-aw-payload-template")) el("cfg-aw-payload-template").value = d.payload_template || "";
  }).catch(e => console.error(e));
}

function saveAlertWebhookConfig(silent) {
  const el = id => document.getElementById(id);
  let headers = {};
  let payload_extra = {};
  const hStr = el("cfg-aw-headers") ? el("cfg-aw-headers").value.trim() : "";
  const peStr = el("cfg-aw-payload-extra") ? el("cfg-aw-payload-extra").value.trim() : "";
  try {
    if (hStr) headers = JSON.parse(hStr);
    if (typeof headers !== "object" || headers === null || Array.isArray(headers)) throw new Error("headers");
  } catch (e) {
    alert(t("config_aw_json_err") + (t("config_aw_headers") || "headers"));
    return Promise.reject(e);
  }
  try {
    if (peStr) payload_extra = JSON.parse(peStr);
    if (typeof payload_extra !== "object" || payload_extra === null || Array.isArray(payload_extra)) throw new Error("extra");
  } catch (e) {
    alert(t("config_aw_json_err") + (t("config_aw_payload_extra") || "payload_extra"));
    return Promise.reject(e);
  }
  let payload_template = el("cfg-aw-payload-template") ? el("cfg-aw-payload-template").value.trim() : "";
  if (payload_template) {
    try {
      JSON.parse(payload_template);
    } catch (e) {
      alert(t("config_aw_json_err") + (t("config_aw_payload_template") || "payload_template"));
      return Promise.reject(e);
    }
  }
  const payload = {
    enabled: el("cfg-aw-enabled") ? el("cfg-aw-enabled").checked : false,
    url: el("cfg-aw-url") ? el("cfg-aw-url").value.trim() : "",
    alert_type: el("cfg-aw-alert-type") ? el("cfg-aw-alert-type").value.trim() : "",
    title: el("cfg-aw-title") ? el("cfg-aw-title").value.trim() : "",
    headers,
    payload_extra,
    payload_template
  };
  return fetch("/api/config/alert_webhook", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).then(r => r.json()).then(data => {
    if (!data.ok) throw new Error(data.error || "保存失败");
    if (!silent) alert(t("config_k8s_saved"));
    return data;
  });
}

function saveAlertsConfig() {
  return savePatrolConfig();
}

function runDeepInspectionCore(opts = {}) {
  showLoading(t("deep_inspecting"));
  return Promise.allSettled([
    fetch("/api/components").then(r => r.json()),
    fetch("/api/security", { method: "POST" }).then(r => r.json())
  ]).then(results => {
    const compR = results[0], secR = results[1];
    if (compR.status === "fulfilled" && Array.isArray(compR.value)) {
      lastComponentData = compR.value;
      renderComponentTable(false);
    }
    if (secR.status === "fulfilled") renderSecurityResult(secR.value);
    return fetch("/api/deep/notify", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ components: lastComponentData,
                             security: secR.status === "fulfilled" ? secR.value : {} })
    }).then(r => r.json());
  }).then(d => {
    hideLoading();
    if (!opts.skipStop) stopInspection(false);
    if (!opts.skipPush) pushReports5003();
    alert(d && d.sent ? t("deep_notify_ok") : t("deep_notify_fail"));
  }).catch(e => {
    hideLoading();
    if (!opts.skipStop) stopInspection(false);
    alert((e && e.message) || t("security_error"));
  });
}

function pushReports5003() {
  fetch("/api/report/push5003", { method: "POST" }).then(r => r.json()).then(d => {
    console.log("5003 报告推送:", d.ok ? "成功" : (d.error || "失败"));
  }).catch(() => {});
}

function startDeepInspection() { startInspection(); }

function loadDeepConfig() {
  fetch("/api/config/deep").then(r => r.json()).then(d => {
    const el = id => document.getElementById(id);
    if (el("cfg-deep-enabled")) el("cfg-deep-enabled").checked = d.enabled !== false;
    if (el("cfg-deep-interval-days")) el("cfg-deep-interval-days").value = d.interval_days || 7;
    if (el("cfg-deep-hour")) el("cfg-deep-hour").value = d.hour != null ? d.hour : 8;
    if (el("cfg-deep-webhook")) el("cfg-deep-webhook").value = d.webhook_url || "";
    if (el("cfg-deep-secret")) el("cfg-deep-secret").value = d.secret || "";
    if (el("cfg-deep-at-all")) el("cfg-deep-at-all").checked = !!d.at_all;
    if (el("cfg-deep-at-mobiles")) el("cfg-deep-at-mobiles").value = (d.at_mobiles || []).join(",");
  }).catch(() => {});
}

function saveDeepConfig(silent) {
  const el = id => document.getElementById(id);
  const payload = {
    enabled: el("cfg-deep-enabled") ? el("cfg-deep-enabled").checked : true,
    interval_days: el("cfg-deep-interval-days") ? el("cfg-deep-interval-days").value : 7,
    hour: el("cfg-deep-hour") ? el("cfg-deep-hour").value : 8,
    webhook_url: el("cfg-deep-webhook") ? el("cfg-deep-webhook").value.trim() : "",
    secret: el("cfg-deep-secret") ? el("cfg-deep-secret").value.trim() : "",
    at_all: el("cfg-deep-at-all") ? el("cfg-deep-at-all").checked : false,
    at_mobiles_str: el("cfg-deep-at-mobiles") ? el("cfg-deep-at-mobiles").value.trim() : ""
  };
  return fetch("/api/config/deep", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).then(r => r.json()).then(data => {
    if (!data.ok) throw new Error(data.error || "深度巡检配置保存失败");
    return data;
  });
}

function savePatrolConfig() {
  return saveScheduleConfig(true)
    .then(() => saveDingtalkConfig(true))
    .then(() => saveAlertWebhookConfig(true))
    .then(() => saveDeepConfig(true))
    .then(() => alert(t("config_k8s_saved")))
    .catch(e => { if (e && e.message) alert(e.message); });
}

function saveDingtalkConfig(silent) {
  const el = id => document.getElementById(id);
  const payload = {
    enabled: el("cfg-dingtalk-enabled") ? el("cfg-dingtalk-enabled").checked : false,
    webhook_url: el("cfg-dingtalk-webhook") ? el("cfg-dingtalk-webhook").value.trim() : "",
    secret: el("cfg-dingtalk-secret") ? el("cfg-dingtalk-secret").value.trim() : "",
    at_all: el("cfg-dingtalk-at-all") ? el("cfg-dingtalk-at-all").checked : false,
    at_mobiles_str: el("cfg-dingtalk-at-mobiles") ? el("cfg-dingtalk-at-mobiles").value.trim() : "",
    report_view_base_url: el("cfg-dingtalk-report-link") ? el("cfg-dingtalk-report-link").value.trim() || "http://<RECEIVER_HOST>:<RECEIVER_PORT>" : "http://<RECEIVER_HOST>:<RECEIVER_PORT>"
  };
  return fetch("/api/config/dingtalk", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).then(r => r.json()).then(data => {
    if (!data.ok) throw new Error(data.error || "保存失败");
    if (!silent) alert(t("config_k8s_saved"));
    return data;
  });
}

function updateScheduleExportRowVisibility() {
  const cb = document.getElementById("cfg-schedule-export-local");
  const row = document.getElementById("cfg-schedule-export-row");
  if (row) row.style.display = cb && cb.checked ? "block" : "none";
}

function updateScheduleIntervalVisibility() {
  const on = document.getElementById("cfg-schedule-interval-enabled");
  const intervalRow = document.getElementById("cfg-schedule-interval-row");
  const fixedRow = document.getElementById("cfg-schedule-fixed-row");
  const enabled = !!(on && on.checked);
  if (intervalRow) intervalRow.style.display = enabled ? "flex" : "none";
  if (fixedRow) fixedRow.style.display = enabled ? "none" : "flex";
}

function loadScheduleConfig() {
  fetch("/api/config/schedule").then(r => r.json()).then(d => {
    const el = id => document.getElementById(id);
    if (el("cfg-schedule-enabled")) el("cfg-schedule-enabled").checked = d.enabled !== false;
    if (el("cfg-schedule-start-hour")) el("cfg-schedule-start-hour").value = d.start_hour != null ? d.start_hour : 9;
    if (el("cfg-schedule-end-hour")) el("cfg-schedule-end-hour").value = d.end_hour != null ? d.end_hour : 20;
    if (el("cfg-schedule-interval-enabled")) el("cfg-schedule-interval-enabled").checked = !!d.interval_enabled;
    if (el("cfg-schedule-interval-hours")) el("cfg-schedule-interval-hours").value = d.interval_hours != null ? d.interval_hours : 1;
    if (el("cfg-schedule-fixed-times")) {
      el("cfg-schedule-fixed-times").value = d.fixed_times_str || (Array.isArray(d.fixed_times) ? d.fixed_times.join(",") : "10:00");
    }
    if (el("cfg-schedule-export-local")) el("cfg-schedule-export-local").checked = !!d.export_local_report;
    if (el("cfg-schedule-output-dir")) el("cfg-schedule-output-dir").value = d.report_output_dir || "report";
    if (el("cfg-schedule-push-enabled")) el("cfg-schedule-push-enabled").checked = !!d.push_enabled;
    if (el("cfg-schedule-receiver-url")) el("cfg-schedule-receiver-url").value = d.receiver_url || "";
    if (el("cfg-schedule-max-pushes")) el("cfg-schedule-max-pushes").value = d.max_pushes_per_day != null ? d.max_pushes_per_day : 10;
    if (el("cfg-schedule-only-abnormal")) el("cfg-schedule-only-abnormal").checked = d.only_on_abnormal !== false;
    if (el("cfg-schedule-daily-random-enabled")) el("cfg-schedule-daily-random-enabled").checked = d.daily_random_window_enabled !== false;
    if (el("cfg-schedule-daily-random-start")) el("cfg-schedule-daily-random-start").value = d.daily_random_window_start || "08:00";
    if (el("cfg-schedule-daily-random-end")) el("cfg-schedule-daily-random-end").value = d.daily_random_window_end || "08:15";
    updateScheduleExportRowVisibility();
    updateScheduleIntervalVisibility();
  }).catch(e => console.error(e));
}

function saveScheduleConfig(silent) {
  const el = id => document.getElementById(id);
  const payload = {
    enabled: el("cfg-schedule-enabled") ? el("cfg-schedule-enabled").checked : true,
    start_hour: parseInt(el("cfg-schedule-start-hour") && el("cfg-schedule-start-hour").value, 10) || 9,
    end_hour: parseInt(el("cfg-schedule-end-hour") && el("cfg-schedule-end-hour").value, 10) || 20,
    interval_enabled: el("cfg-schedule-interval-enabled") ? el("cfg-schedule-interval-enabled").checked : false,
    interval_hours: Math.max(1, parseInt(el("cfg-schedule-interval-hours") && el("cfg-schedule-interval-hours").value, 10) || 1),
    fixed_times_str: el("cfg-schedule-fixed-times") ? el("cfg-schedule-fixed-times").value.trim() : "10:00",
    export_local_report: el("cfg-schedule-export-local") ? el("cfg-schedule-export-local").checked : false,
    report_output_dir: el("cfg-schedule-output-dir") ? el("cfg-schedule-output-dir").value.trim() || "report" : "report",
    push_enabled: el("cfg-schedule-push-enabled") ? el("cfg-schedule-push-enabled").checked : false,
    receiver_url: el("cfg-schedule-receiver-url") ? el("cfg-schedule-receiver-url").value.trim() : "",
    max_pushes_per_day: Math.max(0, parseInt(el("cfg-schedule-max-pushes") && el("cfg-schedule-max-pushes").value, 10) || 0),
    only_on_abnormal: el("cfg-schedule-only-abnormal") ? el("cfg-schedule-only-abnormal").checked : true,
    daily_random_window_enabled: el("cfg-schedule-daily-random-enabled") ? el("cfg-schedule-daily-random-enabled").checked : true,
    daily_random_window_start: el("cfg-schedule-daily-random-start") ? el("cfg-schedule-daily-random-start").value.trim() || "08:00" : "08:00",
    daily_random_window_end: el("cfg-schedule-daily-random-end") ? el("cfg-schedule-daily-random-end").value.trim() || "08:15" : "08:15"
  };
  return fetch("/api/config/schedule", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).then(r => r.json()).then(data => {
    if (!data.ok) throw new Error(data.error || (currentLang === "zh" ? "保存失败" : "Save failed"));
    if (!silent) alert(t("config_k8s_saved"));
    return data;
  });
}

function loadThresholdsConfig() {
  fetch("/api/config/thresholds").then(r => r.json()).then(d => {
    const el = id => document.getElementById(id);
    if (el("cfg-threshold-cpu")) el("cfg-threshold-cpu").value = d.cpu != null ? d.cpu : 80;
    if (el("cfg-threshold-memory")) el("cfg-threshold-memory").value = d.memory != null ? d.memory : 80;
    if (el("cfg-threshold-disk")) el("cfg-threshold-disk").value = d.disk != null ? d.disk : 85;
    if (el("cfg-threshold-disk-mounts") && Array.isArray(d.disk_watch_mounts)) {
      el("cfg-threshold-disk-mounts").value = d.disk_watch_mounts.join(",");
    }
    if (el("cfg-threshold-slow-query")) el("cfg-threshold-slow-query").value = d.slow_query_time != null ? d.slow_query_time : 3;
    if (el("cfg-threshold-growth")) el("cfg-threshold-growth").value = d.resource_growth_percent != null ? d.resource_growth_percent : 1;
    window._thresholds = { cpu: d.cpu, memory: d.memory, disk: d.disk };
  }).catch(e => console.error(e));
}

function saveThresholdsConfig() {
  const el = id => document.getElementById(id);
  const cpu = parseInt(el("cfg-threshold-cpu") && el("cfg-threshold-cpu").value, 10);
  const memory = parseInt(el("cfg-threshold-memory") && el("cfg-threshold-memory").value, 10);
  const disk = parseInt(el("cfg-threshold-disk") && el("cfg-threshold-disk").value, 10);
  const disk_watch_mounts = el("cfg-threshold-disk-mounts") ? el("cfg-threshold-disk-mounts").value.trim() : "";
  const slow_query_time = parseFloat(el("cfg-threshold-slow-query") && el("cfg-threshold-slow-query").value);
  const growth = parseFloat(el("cfg-threshold-growth") && el("cfg-threshold-growth").value);
  if (isNaN(cpu) || cpu < 0 || cpu > 100 || isNaN(memory) || memory < 0 || memory > 100 || isNaN(disk) || disk < 0 || disk > 100) {
    alert(currentLang === "zh" ? "请填写 0–100 的整数" : "Please enter integers 0–100");
    return;
  }
  if (isNaN(growth) || growth < 0 || growth > 100) {
    alert(currentLang === "zh" ? "资源增长阈值须为 0–100 之间的数值" : "Resource growth threshold must be between 0 and 100");
    return;
  }
  if (!isFinite(slow_query_time) || slow_query_time <= 0 || slow_query_time > 3600) {
    alert(currentLang === "zh" ? "慢 SQL 阈值须为 0–3600 秒之间的数值" : "Slow SQL threshold must be between 0 and 3600 seconds");
    return;
  }
  fetch("/api/config/thresholds", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cpu, memory, disk, disk_watch_mounts, slow_query_time, resource_growth_percent: growth })
  }).then(r => r.json()).then(data => {
    if (data.ok) {
      window._thresholds = { cpu, memory, disk, slow_query_time, resource_growth_percent: growth };
      alert(t("config_k8s_saved"));
    } else {
      alert(data.error || (currentLang === "zh" ? "保存失败" : "Save failed"));
    }
  }).catch(e => alert(e.message));
}

function loadConfigHosts() {
  fetch("/api/config/hosts").then(r => r.json()).then(list => {
    const tbody = document.getElementById("config-host-tbody");
    if (!tbody) return;
    tbody.innerHTML = list.map((x, i) =>
      `<tr><td style="width:36px;"><input type="checkbox" class="cfg-bulk-chk" data-kind="hosts" data-key="${_escH(x.ip)}"></td>
       <td>${_escH(x.ip)}</td><td>${_escH(x.port != null && x.port !== "" ? x.port : "22")}</td><td>${_escH(x.username || "-")}</td><td>${_escH(x.name || "-")}</td>
       <td style="white-space:nowrap;">
         <button type="button" class="btn-edit" onclick="configEditHost(${i})">${t("config_edit")}</button>
         <button type="button" class="btn-del" onclick="configDeleteHost('${x.ip.replace(/'/g, "\\'")}')">${t("config_delete")}</button>
       </td></tr>`
    ).join("") || `<tr><td colspan='6' style='color:#9ca3af;'>${t("config_empty")}</td></tr>`;
    _configHostsCache = list;
    _updateBulkBar("hosts");
  }).catch(e => console.error(e));
}

function loadConfigMiddleware() {
  fetch("/api/config/middleware").then(r => r.json()).then(list => {
    const tbody = document.getElementById("config-mw-tbody");
    if (!tbody) return;
    tbody.innerHTML = list.map((x, i) =>
      `<tr><td style="width:36px;"><input type="checkbox" class="cfg-bulk-chk" data-kind="middleware" data-key="${_escH(x.ip)}|${_escH(x.port)}"></td>
       <td>${_escH(x.ip)}</td><td>${_escH(x.port)}</td><td>${_escH(x.name || "-")}</td><td>${_escH(x.username || "-")}</td>
       <td style="white-space:nowrap;">
         <button type="button" class="btn-edit" onclick="configEditMiddleware(${i})">${t("config_edit")}</button>
         <button type="button" class="btn-edit" onclick="configAutoFetchMiddlewareCredential('${x.ip.replace(/'/g, "\\'")}', '${(x.port+"").replace(/'/g, "\\'")}', '${(x.name||"").replace(/'/g, "\\'")}')">${t("config_mw_auto_cred_short")}</button>
         <button type="button" class="btn-del" onclick="configDeleteMiddleware('${x.ip.replace(/'/g, "\\'")}', '${(x.port+"").replace(/'/g, "\\'")}')">${t("config_delete")}</button>
       </td></tr>`
    ).join("") || `<tr><td colspan='6' style='color:#9ca3af;'>${t("config_empty")}</td></tr>`;
    _configMwCache = list;
    _updateBulkBar("middleware");
  }).catch(e => console.error(e));
}

function loadConfigDatabases() {
  fetch("/api/config/databases").then(r => r.json()).then(list => {
    const tbody = document.getElementById("config-db-tbody");
    if (!tbody) return;
    tbody.innerHTML = list.map((x, i) =>
      `<tr><td style="width:36px;"><input type="checkbox" class="cfg-bulk-chk" data-kind="databases" data-key="${_escH(x.host)}|${_escH(x.port)}"></td>
       <td>${_escH(x.host)}</td><td>${_escH(x.port)}</td><td>${_escH(x.username || "-")}</td><td>${_escH(x.type)}</td>
       <td style="white-space:nowrap;">
         <button type="button" class="btn-edit" onclick="configEditDatabase(${i})">${t("config_edit")}</button>
         <button type="button" class="btn-edit" onclick="configAutoFetchDatabaseCredential('${x.host.replace(/'/g, "\\'")}', '${(x.port+"").replace(/'/g, "\\'")}', '${(x.type||"").replace(/'/g, "\\'")}')">${t("config_auto_cred")}</button>
         <button type="button" class="btn-del" onclick="configDeleteDatabase('${x.host.replace(/'/g, "\\'")}', '${(x.port+"").replace(/'/g, "\\'")}')">${t("config_delete")}</button>
       </td></tr>`
    ).join("") || `<tr><td colspan='6' style='color:#9ca3af;'>${t("config_empty")}</td></tr>`;
    _configDbCache = list;
    _updateBulkBar("databases");
  }).catch(e => console.error(e));
}

// ---------- 配置项修改 / 批量删除 ----------
let _configHostsCache = [];
let _configMwCache = [];
let _configDbCache = [];

function _updateBulkBar(kind) {
  const bar = document.getElementById("cfg-bulk-bar-" + kind);
  if (!bar) return;
  const n = document.querySelectorAll(`.cfg-bulk-chk[data-kind="${kind}"]:checked`).length;
  bar.style.display = n > 0 ? "flex" : "none";
  const btn = document.getElementById("cfg-bulk-del-" + kind);
  if (btn) btn.textContent = `${t("config_bulk_delete")} (${n})`;
}

function configToggleBulk(kind, checked) {
  document.querySelectorAll(`.cfg-bulk-chk[data-kind="${kind}"]`).forEach(el => { el.checked = checked; });
  _updateBulkBar(kind);
}

function configBulkDelete(kind) {
  const chks = Array.from(document.querySelectorAll(`.cfg-bulk-chk[data-kind="${kind}"]:checked`));
  if (!chks.length) { alert(t("config_bulk_none")); return; }
  if (!confirm(t("config_bulk_confirm").replace("{n}", chks.length))) return;
  let body = null;
  if (kind === "hosts") body = { ips: chks.map(c => c.getAttribute("data-key")) };
  else if (kind === "middleware") body = { items: chks.map(c => { const [ip, port] = c.getAttribute("data-key").split("|"); return { ip, port }; }) };
  else body = { items: chks.map(c => { const [host, port] = c.getAttribute("data-key").split("|"); return { host, port }; }) };
  fetch("/api/config/" + kind, { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .then(r => r.json()).then(d => {
      if (!d.ok) { alert(d.error || "删除失败"); return; }
      alert(t("config_bulk_done").replace("{n}", chks.length));
      if (kind === "hosts") loadConfigHosts();
      else if (kind === "middleware") loadConfigMiddleware();
      else loadConfigDatabases();
    }).catch(e => alert(String(e.message || e)));
}

function configEditHost(idx) {
  const x = _configHostsCache[idx];
  if (!x) return;
  const port = prompt(t("config_edit_port"), x.port || 22);
  if (port === null) return;
  const user = prompt(t("config_edit_user"), x.username || "");
  if (user === null) return;
  const pwd = prompt(t("config_edit_pwd"), x.password || "");
  if (pwd === null) return;
  const name = prompt(t("config_edit_name"), x.name || "");
  if (name === null) return;
  fetch("/api/config/hosts", { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ip: x.ip, port: port || 22, username: user, password: pwd, name }) })
    .then(r => r.json()).then(d => {
      if (!d.ok) { alert(d.error || "保存失败"); return; }
      loadConfigHosts();
    }).catch(e => alert(String(e.message || e)));
}

function configEditMiddleware(idx) {
  const x = _configMwCache[idx];
  if (!x) return;
  const name = prompt(t("config_edit_name"), x.name || "");
  if (name === null) return;
  const user = prompt(t("config_edit_user"), x.username || "");
  if (user === null) return;
  const pwd = prompt(t("config_edit_pwd"), x.password || "");
  if (pwd === null) return;
  fetch("/api/config/middleware", { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ip: x.ip, port: x.port, name, username: user, password: pwd }) })
    .then(r => r.json()).then(d => {
      if (!d.ok) { alert(d.error || "保存失败"); return; }
      loadConfigMiddleware();
    }).catch(e => alert(String(e.message || e)));
}

function configEditDatabase(idx) {
  const x = _configDbCache[idx];
  if (!x) return;
  const user = prompt(t("config_edit_user"), x.username || "");
  if (user === null) return;
  const pwd = prompt(t("config_edit_pwd"), x.password || "");
  if (pwd === null) return;
  fetch("/api/config/databases", { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ old_host: x.host, old_port: x.port, host: x.host, port: x.port,
                           username: user, password: pwd, type: x.type }) })
    .then(r => r.json()).then(d => {
      if (!d.ok) { alert(d.error || "保存失败"); return; }
      loadConfigDatabases();
    }).catch(e => alert(String(e.message || e)));
}

let k8sKubeconfigs = [];
let k8sNsModalCluster = "";

function normalizeK8sItem(item) {
  const c = { ...item };
  c.inspect_ns_mode = (c.inspect_ns_mode === "selected") ? "selected" : "all";
  if (!Array.isArray(c.namespaces)) c.namespaces = [];
  return c;
}

function kubeconfigServerHint(content) {
  if (!content) return "";
  const m = String(content).match(/^\s*server:\s*(\S+)/m);
  return m ? m[1].slice(0, 100) : "";
}

function appendK8sNsCheckboxRow(parent, ns, pending, cbClass) {
  const lab = document.createElement("label");
  lab.style.cssText = "display:flex;align-items:center;gap:6px;margin:4px 0;";
  const cb = document.createElement("input");
  cb.type = "checkbox";
  cb.className = cbClass || "k8s-ns-cb-modal";
  cb.value = ns;
  if (pending.includes(ns)) cb.checked = true;
  lab.appendChild(cb);
  lab.appendChild(document.createTextNode(" " + ns));
  parent.appendChild(lab);
}

function k8sNamespaceSelectInGroup(groupEl, checked) {
  if (!groupEl) return;
  groupEl.querySelectorAll(".k8s-ns-cb-modal").forEach(cb => {
    cb.checked = checked;
  });
}

function buildK8sNsGroupHeaderRow(titleText) {
  const row = document.createElement("div");
  row.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;padding-bottom:6px;border-bottom:1px solid #e5e7eb;flex-wrap:wrap;";
  const title = document.createElement("span");
  title.style.cssText = "font-weight:600;font-size:12px;color:#1f2937;word-break:break-all;";
  title.textContent = titleText;
  const btnWrap = document.createElement("div");
  btnWrap.style.cssText = "display:flex;gap:6px;flex-shrink:0;";
  row.appendChild(title);
  row.appendChild(btnWrap);
  return { row, title, btnWrap };
}

function attachK8sNsGroupButtons(btnWrap, groupEl) {
  const mk = (label, val) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "btn-inspect k8s-ns-group-btn";
    b.style.cssText = "padding:2px 8px;font-size:11px;";
    b.textContent = label;
    b.onclick = () => k8sNamespaceSelectInGroup(groupEl, val);
    return b;
  };
  btnWrap.appendChild(mk(t("config_k8s_ns_group_all"), true));
  btnWrap.appendChild(mk(t("config_k8s_ns_group_none"), false));
}

function loadK8sNamespaceOptionsForCluster(silentError) {
  const statusEl = document.getElementById("k8s-cluster-ns-status");
  const box = document.getElementById("k8s-cluster-ns-checkboxes");
  if (!box || !k8sNsModalCluster) return;
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.textContent = t("config_k8s_ns_loading");
  }
  const url = "/api/k8s/namespaces?cluster=" + encodeURIComponent(k8sNsModalCluster);
  fetch(url)
    .then(r => r.json())
    .then(data => {
      if (statusEl) statusEl.style.display = "none";
      const err = data.error;
      const list = data.namespaces || [];
      const byCluster = data.by_cluster && typeof data.by_cluster === "object" ? data.by_cluster : {};
      const clusterKeys = Object.keys(byCluster).sort();
      const errs = data.errors && typeof data.errors === "object" ? data.errors : {};
      const hasGrouped = clusterKeys.length > 0;

      if (err && !list.length && !hasGrouped) {
        box.innerHTML = `<span style="color:#9ca3af;">${String(err).replace(/</g, "&lt;")}</span>`;
        if (!silentError) alert(err);
        return;
      }
      if (!list.length && !hasGrouped) {
        box.innerHTML = `<span style="color:#9ca3af;">${t("config_k8s_ns_none")}</span>`;
        return;
      }

      const row = k8sKubeconfigs.find(x => (x.name || "").trim() === k8sNsModalCluster.trim());
      const pending = row && Array.isArray(row.namespaces) ? row.namespaces.slice() : [];
      box.innerHTML = "";

      if (hasGrouped) {
        clusterKeys.forEach((cluster, idx) => {
          const nss = byCluster[cluster] || [];
          const group = document.createElement("div");
          group.className = "k8s-ns-group";
          if (idx) group.style.marginTop = "12px";
          const { row: hdr, btnWrap } = buildK8sNsGroupHeaderRow(cluster);
          attachK8sNsGroupButtons(btnWrap, group);
          const body = document.createElement("div");
          nss.forEach(ns => appendK8sNsCheckboxRow(body, ns, pending, "k8s-ns-cb-modal"));
          group.appendChild(hdr);
          group.appendChild(body);
          box.appendChild(group);
        });
      } else {
        const group = document.createElement("div");
        group.className = "k8s-ns-group";
        const { row: hdr, btnWrap } = buildK8sNsGroupHeaderRow(t("config_k8s_ns_list_title"));
        attachK8sNsGroupButtons(btnWrap, group);
        const body = document.createElement("div");
        list.forEach(ns => appendK8sNsCheckboxRow(body, ns, pending, "k8s-ns-cb-modal"));
        group.appendChild(hdr);
        group.appendChild(body);
        box.appendChild(group);
      }

      const errKeys = Object.keys(errs);
      if (errKeys.length) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "margin-top:10px;padding:8px;background:#fef2f2;border-radius:6px;font-size:12px;color:#991b1b;";
        wrap.innerHTML = errKeys.map(k => `<div style="margin-top:4px;"><strong>${String(k).replace(/</g, "&lt;")}</strong>: ${String(errs[k]).replace(/</g, "&lt;")}</div>`).join("");
        box.appendChild(wrap);
      }
    })
    .catch(e => {
      if (statusEl) statusEl.style.display = "none";
      if (!silentError) alert(e.message);
    });
}

function openK8sClusterNsModal(elOrName) {
  let clusterName = "";
  if (elOrName && typeof elOrName === "object" && elOrName.getAttribute) {
    clusterName = (elOrName.getAttribute("data-cluster") || "").trim();
  } else {
    clusterName = String(elOrName || "").trim();
  }
  k8sNsModalCluster = clusterName;
  const modal = document.getElementById("k8s-cluster-ns-modal");
  const titleEl = document.getElementById("k8s-cluster-ns-modal-title");
  if (titleEl) titleEl.textContent = `${t("config_k8s_pick_ns")} — ${k8sNsModalCluster}`;
  if (modal) modal.style.display = "flex";
  const box = document.getElementById("k8s-cluster-ns-checkboxes");
  if (box) box.innerHTML = "";
  loadK8sNamespaceOptionsForCluster(true);
}

function closeK8sClusterNsModal() {
  const modal = document.getElementById("k8s-cluster-ns-modal");
  if (modal) modal.style.display = "none";
  k8sNsModalCluster = "";
}

function saveK8sClusterNsModal() {
  const name = k8sNsModalCluster;
  const c = k8sKubeconfigs.find(x => (x.name || "").trim() === name.trim());
  if (!c) {
    closeK8sClusterNsModal();
    return;
  }
  const arr = [...new Set(Array.from(document.querySelectorAll("#k8s-cluster-ns-checkboxes .k8s-ns-cb-modal:checked")).map(cb => cb.value))];
  if (c.inspect_ns_mode === "selected" && arr.length === 0) {
    alert(t("config_k8s_ns_need_one"));
    return;
  }
  c.namespaces = arr;
  saveConfigK8s(true);
  closeK8sClusterNsModal();
  renderK8sKubeconfigList();
}

function k8sRestartAbnormalDaysFromForm() {
  const inp = document.getElementById("cfg-k8s-restart-days");
  if (!inp) return 3;
  const n = parseInt(inp.value, 10);
  if (isNaN(n) || n < 1) return 3;
  return Math.min(365, n);
}

function k8sRestartCountThresholdFromForm() {
  const inp = document.getElementById("cfg-k8s-restart-count");
  if (!inp) return 5;
  const raw = (inp.value || "").trim();
  if (raw === "") return 5;
  const n = parseInt(raw, 10);
  if (isNaN(n) || n < 1) return 5;
  return Math.min(10000, n);
}

function k8sCertExpiryWarnDaysFromForm() {
  const inp = document.getElementById("cfg-k8s-cert-expiry-days");
  if (!inp) return 7;
  const raw = (inp.value || "").trim();
  if (raw === "") return 7;
  const n = parseInt(raw, 10);
  if (isNaN(n)) return 7;
  return Math.max(0, Math.min(365, n));
}

function loadConfigK8s() {
  fetch("/api/config/k8s").then(r => r.json()).then(cfg => {
    k8sKubeconfigs = Array.isArray(cfg.kubeconfigs) ? cfg.kubeconfigs.map(normalizeK8sItem) : [];
    const rd = document.getElementById("cfg-k8s-restart-days");
    if (rd) {
      let v = cfg.restart_abnormal_days;
      if (v == null || v === "") v = 3;
      const n = parseInt(v, 10);
      rd.value = (isNaN(n) || n < 1) ? 3 : Math.min(365, n);
    }
    const rc = document.getElementById("cfg-k8s-restart-count");
    if (rc) {
      let v0 = cfg.restart_count_threshold;
      if (v0 == null || v0 === "") v0 = 5;
      const n0 = parseInt(v0, 10);
      rc.value = (isNaN(n0) || n0 < 1) ? 5 : Math.min(10000, n0);
    }
    const cwd = document.getElementById("cfg-k8s-cert-expiry-days");
    if (cwd) {
      let v2 = cfg.cert_expiry_warn_days;
      if (v2 == null || v2 === "") v2 = 7;
      const n2 = parseInt(v2, 10);
      cwd.value = (isNaN(n2) || n2 < 0) ? 7 : Math.min(365, n2);
    }
    const scope = (cfg.cert_user_scope || "all").toString().trim().toLowerCase();
    const ra = document.getElementById("cfg-k8s-cert-scope-admin");
    const rAll = document.getElementById("cfg-k8s-cert-scope-all");
    if (ra && rAll) {
      if (scope === "admin_only") {
        ra.checked = true;
        rAll.checked = false;
      } else {
        rAll.checked = true;
        ra.checked = false;
      }
    }
    renderK8sKubeconfigList();
  }).catch(e => console.error(e));
}

function k8sOnClusterModeChangeFromSelect(sel) {
  const name = (sel.getAttribute("data-cluster") || "").trim();
  const mode = sel.value;
  const c = k8sKubeconfigs.find(x => (x.name || "").trim() === name);
  if (!c) return;
  c.inspect_ns_mode = mode;
  if (mode === "all") c.namespaces = [];
  renderK8sKubeconfigList();
  saveConfigK8s(true);
}

function renderK8sKubeconfigList() {
  const el = document.getElementById("k8s-kubeconfig-list");
  if (!el) return;
  if (!k8sKubeconfigs.length) {
    el.innerHTML = `<div style="color:#9ca3af;">${t("config_empty")}</div>`;
    return;
  }
  el.innerHTML = k8sKubeconfigs.map((c, i) => {
    const nameRaw = c.name || "";
    const nameEsc = nameRaw.replace(/</g, "&lt;");
    const hintRaw = kubeconfigServerHint(c.content);
    const hintDisp = hintRaw.replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const hintTitle = hintRaw.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
    const hintHtml = hintRaw
      ? `<span style="font-size:12px;color:#6b7280;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${hintTitle}">${hintDisp}</span>`
      : `<span style="font-size:12px;color:#9ca3af;">—</span>`;
    const mode = (c.inspect_ns_mode === "selected") ? "selected" : "all";
    const dataClusterAttr = nameRaw.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
    const pickBtn = mode === "selected"
      ? `<button type="button" class="btn-inspect" style="padding:4px 10px;font-size:12px;" data-cluster="${dataClusterAttr}" onclick="openK8sClusterNsModal(this)">${t("config_k8s_pick_ns")}</button>`
      : "";
    return `<div style="display:flex;align-items:center;gap:8px;margin:8px 0;flex-wrap:wrap;">
      <span style="min-width:20px;color:#9ca3af;font-size:12px;">${i + 1}.</span>
      <select class="k8s-cluster-mode-select" data-cluster="${dataClusterAttr}" onchange="k8sOnClusterModeChangeFromSelect(this)" style="padding:4px 8px;font-size:12px;border-radius:6px;border:1px solid #d1d5db;max-width:180px;">
        <option value="all" ${mode === "all" ? "selected" : ""}>${t("config_k8s_ns_mode_all")}</option>
        <option value="selected" ${mode === "selected" ? "selected" : ""}>${t("config_k8s_ns_mode_selected_short")}</option>
      </select>
      <span style="min-width:100px;font-weight:600;">${nameEsc}</span>
      ${hintHtml}
      ${pickBtn}
      <button type="button" class="btn-del" onclick="removeK8sKubeconfig('${(c.name || '').replace(/'/g, "\\'")}')">${t("config_delete")}</button>
    </div>`;
  }).join("");
}

function addK8sKubeconfig() {
  const name = (document.getElementById("cfg-k8s-name") || {}).value.trim();
  const content = (document.getElementById("cfg-k8s-kubeconfig") || {}).value.trim();
  if (!name) { alert(t("config_err_k8s_name")); return; }
  if (!content) { alert(t("config_err_k8s_kubeconfig")); return; }
  k8sKubeconfigs = k8sKubeconfigs.filter(c => (c.name || "").trim() !== name);
  k8sKubeconfigs.push({ name, content, inspect_ns_mode: "all", namespaces: [] });
  document.getElementById("cfg-k8s-name").value = "";
  document.getElementById("cfg-k8s-kubeconfig").value = "";
  renderK8sKubeconfigList();
  saveConfigK8s(true);
}

function removeK8sKubeconfig(name) {
  k8sKubeconfigs = k8sKubeconfigs.filter(c => (c.name || "").trim() !== name);
  renderK8sKubeconfigList();
  saveConfigK8s(true);
}

function k8sCertUserScopeFromForm() {
  const ra = document.getElementById("cfg-k8s-cert-scope-admin");
  if (ra && ra.checked) return "admin_only";
  return "all";
}

function saveConfigK8s(silent = false) {
  fetch("/api/config/k8s", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      kubeconfigs: k8sKubeconfigs,
      watch_namespaces: [],
      restart_abnormal_days: k8sRestartAbnormalDaysFromForm(),
      restart_count_threshold: k8sRestartCountThresholdFromForm(),
      cert_expiry_warn_days: k8sCertExpiryWarnDaysFromForm(),
      cert_user_scope: k8sCertUserScopeFromForm()
    })
  }).then(r => r.json()).then(data => {
    if (data.ok) {
      if (!silent) alert(t("config_k8s_saved"));
    } else {
      if (!silent) alert(data.error || "保存失败");
    }
  }).catch(e => { if (!silent) alert(e.message); });
}

function configAddHost() {
  const ip = (document.getElementById("cfg-host-ip") || {}).value.trim();
  if (!ip) { alert(t("config_err_ip_required")); return; }
  const port = (document.getElementById("cfg-host-port") || {}).value.trim() || "22";
  const username = (document.getElementById("cfg-host-user") || {}).value.trim();
  const password = (document.getElementById("cfg-host-pwd") || {}).value.trim();
  const name = (document.getElementById("cfg-host-name") || {}).value.trim();
  fetch("/api/config/hosts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [{ ip, port, username, password, name }] }) })
    .then(r => r.json()).then(data => { if (data.ok) { loadConfigHosts(); document.getElementById("cfg-host-ip").value = ""; (document.getElementById("cfg-host-port") || {}).value = "22"; document.getElementById("cfg-host-user").value = ""; document.getElementById("cfg-host-pwd").value = ""; document.getElementById("cfg-host-name").value = ""; } else alert(data.error || "添加失败"); }).catch(e => alert(e.message));
}

function configBatchAddHosts() {
  const ta = document.getElementById("cfg-host-batch");
  const text = (ta || {}).value.trim();
  if (!text) { alert(t("config_err_ip_required")); return; }
  const lines = text.split(/\n/).map(l => l.trim()).filter(Boolean);
  const items = lines.map(line => {
    const parts = line.split(":").map(p => p.trim());
    if (parts.length >= 5) {
      return { ip: parts[0], port: parts[1] || "22", username: parts[2] || "", password: parts[3] || "", name: parts[4] || "" };
    }
    if (parts.length === 4) {
      return { ip: parts[0], port: "22", username: parts[1] || "", password: parts[2] || "", name: parts[3] || "" };
    }
    if (parts.length === 2 && /^\d+$/.test(parts[1])) {
      return { ip: parts[0], port: parts[1], username: "", password: "", name: "" };
    }
    return { ip: parts[0], port: "22", username: parts[1] || "", password: parts[2] || "", name: parts[3] || "" };
  });
  fetch("/api/config/hosts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items }) })
    .then(r => r.json()).then(data => { if (data.ok) { loadConfigHosts(); ta.value = ""; alert(t("config_added") + " " + data.count); } else alert(data.error || "添加失败"); }).catch(e => alert(e.message));
}

function configDeleteHost(ip) {
  if (!confirm(t("config_confirm_delete_host") + " " + ip + "？")) return;
  fetch("/api/config/hosts", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ip }) })
    .then(r => r.json()).then(data => { if (data.ok) loadConfigHosts(); else alert(data.error); }).catch(e => alert(e.message));
}

function configAddMiddleware() {
  const ip = (document.getElementById("cfg-mw-ip") || {}).value.trim();
  const port = (document.getElementById("cfg-mw-port") || {}).value.trim();
  const name = (document.getElementById("cfg-mw-name") || {}).value.trim();
  const username = (document.getElementById("cfg-mw-user") || {}).value.trim();
  const password = (document.getElementById("cfg-mw-pwd") || {}).value.trim();
  if (!ip || !port) { alert(t("config_err_ip_port_required")); return; }
  fetch("/api/config/middleware", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [{ ip, port, name, username, password }] }) })
    .then(r => r.json()).then(data => {
      if (data.ok) {
        loadConfigMiddleware();
        document.getElementById("cfg-mw-ip").value = "";
        document.getElementById("cfg-mw-port").value = "";
        document.getElementById("cfg-mw-name").value = "";
        (document.getElementById("cfg-mw-user") || {}).value = "";
        (document.getElementById("cfg-mw-pwd") || {}).value = "";
      } else alert(data.error || "添加失败");
    }).catch(e => alert(e.message));
}

function configAutoFetchMiddlewareCredential(ip, port, name) {
  const useIp = ip || (document.getElementById("cfg-mw-ip") || {}).value.trim();
  const usePort = port || (document.getElementById("cfg-mw-port") || {}).value.trim();
  const useName = name || (document.getElementById("cfg-mw-name") || {}).value.trim();
  if (!useIp || !usePort) { alert(t("config_err_ip_port_required")); return; }
  fetch("/api/middleware/auto-credential", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ip: useIp, port: usePort, name: useName, apply: true })
  }).then(r => r.json()).then(d => {
    if (!d || !d.ok) { alert((d && d.error) || t("config_mw_auto_cred_failed")); return; }
    // 同一服务在 ConfigMap 中有多套实例（如 REDIS_* 与 UBMP_REDIS_*）→ 让用户选择
    if (d.need_choice && Array.isArray(d.candidates) && d.candidates.length > 1) {
      const lines = d.candidates.map((c, i) => (i + 1) + ". " + (c.label || c.service || "") +
        (c.user ? "  用户=" + c.user : "") + (c.host ? "  " + c.host : "") + (c.port ? ":" + c.port : ""));
      const pick = prompt((d.message || t("config_mw_auto_cred_multi")) + "\n" + lines.join("\n"), "1");
      if (pick === null) return;
      const c = d.candidates[parseInt(pick, 10) - 1];
      if (!c) { alert(t("config_mw_auto_cred_failed")); return; }
      saveMiddlewareCredential(useIp, usePort, c.user || "", c.password || "", c.host || "", c.port || "");
      return;
    }
    if (!d.password) { alert((d.note || t("config_mw_auto_cred_failed"))); return; }
    if (!ip) {
      (document.getElementById("cfg-mw-user") || {}).value = d.username || "";
      (document.getElementById("cfg-mw-pwd") || {}).value = d.password || "";
      alert(t("config_mw_auto_cred_ok"));
      return;
    }
    saveMiddlewareCredential(useIp, usePort, d.username || "", d.password || "", d.service_host || "", d.service_port || "");
  }).catch(e => alert(e.message));
}

function saveMiddlewareCredential(ip, port, user, pwd, serviceHost, servicePort) {
  fetch("/api/config/middleware", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ip: ip, port: port, username: user, password: pwd,
                           service_host: serviceHost || "", service_port: servicePort || "" })
  }).then(r => r.json()).then(res => {
    if (res && res.ok) { loadConfigMiddleware(); alert(t("config_mw_auto_cred_ok")); }
    else alert((res && res.error) || t("config_mw_auto_cred_failed"));
  }).catch(e => alert(e.message));
}

function configAutoFetchDatabaseCredential(host, port, type) {
  fetch("/api/middleware/auto-credential", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ip: host, port: port, name: type || "", apply: true })
  }).then(r => r.json()).then(d => {
    if (!d || !d.ok) { alert((d && d.error) || t("config_mw_auto_cred_failed")); return; }
    if (d.need_choice && Array.isArray(d.candidates) && d.candidates.length > 1) {
      const lines = d.candidates.map((c, i) => (i + 1) + ". " + (c.label || c.service || "") +
        (c.user ? "  用户=" + c.user : "") + (c.host ? "  " + c.host : "") + (c.port ? ":" + c.port : ""));
      const pick = prompt((d.message || t("config_mw_auto_cred_multi")) + "\n" + lines.join("\n"), "1");
      if (pick === null) return;
      const c = d.candidates[parseInt(pick, 10) - 1];
      if (!c) { alert(t("config_mw_auto_cred_failed")); return; }
      saveDatabaseCredential(host, port, c.user || "", c.password || "");
      return;
    }
    if (!d.password) { alert((d.note || t("config_mw_auto_cred_failed"))); return; }
    saveDatabaseCredential(host, port, d.username || "", d.password || "");
  }).catch(e => alert(e.message));
}

function saveDatabaseCredential(host, port, user, pwd) {
  fetch("/api/config/databases", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ old_host: host, old_port: port, host: host, port: port, username: user, password: pwd })
  }).then(r => r.json()).then(res => {
    if (res && res.ok) { loadConfigDatabases(); alert(t("config_mw_auto_cred_ok")); }
    else alert((res && res.error) || t("config_mw_auto_cred_failed"));
  }).catch(e => alert(e.message));
}

function configBatchAddMiddleware() {
  const ta = document.getElementById("cfg-mw-batch");
  const text = (ta || {}).value.trim();
  if (!text) { alert(t("config_err_ip_port_required")); return; }
  const lines = text.split(/\n/).map(l => l.trim()).filter(Boolean);
  const items = lines.map(line => {
    const parts = line.split(":");
    return { ip: parts[0].trim(), port: (parts[1] || "").trim(), name: (parts[2] || "").trim() };
  }).filter(x => x.ip && x.port);
  fetch("/api/config/middleware", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items }) })
    .then(r => r.json()).then(data => { if (data.ok) { loadConfigMiddleware(); ta.value = ""; alert(t("config_added") + " " + data.count); } else alert(data.error || "添加失败"); }).catch(e => alert(e.message));
}

function configDeleteMiddleware(ip, port) {
  if (!confirm(t("config_confirm_delete_mw") + " " + ip + ":" + port + "？")) return;
  fetch("/api/config/middleware", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [{ ip, port }] }) })
    .then(r => r.json()).then(data => { if (data.ok) loadConfigMiddleware(); else alert(data.error); }).catch(e => alert(e.message));
}

function configAddDatabase() {
  const host = (document.getElementById("cfg-db-host") || {}).value.trim();
  const port = (document.getElementById("cfg-db-port") || {}).value.trim();
  const username = (document.getElementById("cfg-db-user") || {}).value.trim();
  const password = (document.getElementById("cfg-db-pwd") || {}).value.trim();
  const type = (document.getElementById("cfg-db-type") || {}).value || "mysql";
  if (!host || !port || (!username && type !== "redis")) { alert(t("config_err_db_required")); return; }
  fetch("/api/config/databases", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [{ host, port, username, password, type }] }) })
    .then(r => r.json()).then(data => { if (data.ok) { loadConfigDatabases(); document.getElementById("cfg-db-host").value = ""; document.getElementById("cfg-db-port").value = ""; document.getElementById("cfg-db-user").value = ""; document.getElementById("cfg-db-pwd").value = ""; } else alert(data.error || "添加失败"); }).catch(e => alert(e.message));
}

function configBatchAddDatabases() {
  const ta = document.getElementById("cfg-db-batch");
  const text = (ta || {}).value.trim();
  if (!text) { alert(t("config_err_db_required")); return; }
  const lines = text.split(/\n/).map(l => l.trim()).filter(Boolean);
  const items = lines.map(line => {
    const parts = line.split(":");
    return { host: parts[0].trim(), port: (parts[1] || "").trim(), username: (parts[2] || "").trim(), password: (parts[3] || "").trim(), type: (parts[4] || "mysql").trim() };
  }).filter(x => x.host && x.port && (x.username || x.type === "redis"));
  fetch("/api/config/databases", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items }) })
    .then(r => r.json()).then(data => { if (data.ok) { loadConfigDatabases(); ta.value = ""; alert(t("config_added") + " " + data.count); } else alert(data.error || "添加失败"); }).catch(e => alert(e.message));
}

function configDeleteDatabase(host, port) {
  if (!confirm(t("config_confirm_delete_db") + " " + host + ":" + port + "？")) return;
  fetch("/api/config/databases", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [{ host, port }] }) })
    .then(r => r.json()).then(data => { if (data.ok) loadConfigDatabases(); else alert(data.error); }).catch(e => alert(e.message));
}

// 语言切换时更新巡检按钮文字
function updateInspectionButtons() {
  const btnStart = document.getElementById("btn-start-inspect");
  const btnStop = document.getElementById("btn-stop-inspect");
  const statusText = document.getElementById("status-text");
  
  if (btnStart) btnStart.innerText = t("btn_start_inspect");
  if (btnStop) btnStop.innerText = t("btn_stop_inspect");
  if (statusText && inspectionSessionActive) {
    statusText.innerText = t("status_inspecting");
  }
}

// 页面卸载时清除定时器
window.addEventListener("beforeunload", () => {
  if (inspectionInterval) {
    clearInterval(inspectionInterval);
    inspectionInterval = null;
  }
});

// 页面可见性变化时，如果页面隐藏则停止巡检
document.addEventListener("visibilitychange", () => {
  if (document.hidden && inspectionInterval) {
    // 页面隐藏时停止巡检
    stopInspection();
  }
});

// ---------- 上次巡检结果恢复 ----------
function applyLastInspection(d) {
  if (!d || !d.updated_at) return;
  lastHostData = Array.isArray(d.hosts) ? d.hosts : [];
  lastMiddlewareData = Array.isArray(d.middleware) ? d.middleware : [];
  lastK8sData = Array.isArray(d.k8s) ? d.k8s : [];
  lastDatabaseData = Array.isArray(d.databases) ? d.databases : [];
  lastComponentData = Array.isArray(d.components) ? d.components : [];
  renderHostTable(false);
  renderMiddlewareTable(false);
  renderK8sTable(false);
  renderDatabaseTable(false);
  renderComponentTable(false);
  if (d.summary) applySummaryData(d.summary);
  hasInspectionData = true;
  const activeTab = document.querySelector(".tab-btn--active");
  const id = activeTab ? activeTab.id : "tab-host";
  if (id === "tab-host") show("table-host");
  else if (id === "tab-middleware") show("table-middleware");
  else if (id === "tab-k8s") show("table-k8s");
  else if (id === "tab-database") show("table-database");
  console.log("已恢复上次巡检结果:", d.updated_at);
}

document.addEventListener("DOMContentLoaded",()=>{
  // 确保页面加载时停止任何可能的巡检
  if (inspectionInterval) {
    clearInterval(inspectionInterval);
    inspectionInterval = null;
  }
  
  // 确保按钮状态正确初始化
  const btnStart = document.getElementById("btn-start-inspect");
  const btnStop = document.getElementById("btn-stop-inspect");
  const statusEl = document.getElementById("inspection-status");
  const indicatorEl = document.getElementById("status-indicator");
  
  if (btnStart) {
    btnStart.style.display = "inline-block";
    btnStart.disabled = false;
  }
  if (btnStop) {
    btnStop.style.display = "none";
    btnStop.disabled = false;
  }
  if (statusEl) {
    statusEl.style.display = "none";
  }
  if (indicatorEl) {
    indicatorEl.classList.remove("active");
  }
  
  // 强制重置inspectionInterval
  inspectionInterval = null;
  
  console.log("页面初始化完成，巡检状态已重置");
  
  // 初始化页面（只设置语言，不加载数据，等待用户手动开始巡检）
  // 主题名称由服务端在 HTML 中直接输出，避免刷新时先显示旧标题再闪烁
  switchLang("zh");
  loadDeepConfig();

  // 显示空表格提示，不加载数据
  setTab("host", false);

  // 恢复上一次巡检结果（若有）
  fetch("/api/last").then(r => r.json()).then(d => {
    if (d && d.updated_at && ((d.hosts || []).length || (d.middleware || []).length ||
        (d.k8s || []).length || (d.databases || []).length || (d.components || []).length)) {
      applyLastInspection(d);
    }
  }).catch(() => {});
  
  // 不自动加载统计数据，等待用户点击"开始巡检"
  // loadSummary(); // 已注释，不自动加载
});

// ---------- 探测结果凭据补填 ----------
let credRows = [];

function extractNacosCreds() {
  const host = (document.getElementById("disc-nacos-host") || {}).value.trim();
  if (!host) { alert(t("discover_need_targets")); return; }
  const port = (document.getElementById("disc-nacos-port") || {}).value.trim() || "8848";
  const user = (document.getElementById("disc-nacos-user") || {}).value.trim();
  const pwd = (document.getElementById("disc-nacos-pwd") || {}).value;
  _discStatus(t("nacos_cred_running"));
  fetch("/api/discover/nacos-credentials", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ host, port, username: user, password: pwd, apply: false }),
  }).then(r => r.json()).then(d => {
    if (!d.ok) { _discStatus(""); alert(d.error || t("slowsql_error")); return; }
    const found = (d.extracted || []).map(x => `${x.type}:${x.username || "-"}${x.has_password ? "(含密码)" : ""}`).join(", ");
    _discStatus(t("nacos_cred_done") + `（扫描 ${d.configs_scanned} 份配置，命中: ${found || "无"}）`);
    _renderPendingCredentials(d.pending || [], "nacos");
    renderCredEditor();
  }).catch(e => { _discStatus(""); alert(String(e.message || e)); });
}

function extractK8sCmCreds() {
  const ns = (document.getElementById("disc-cm-ns") || {}).value.trim() || "space";
  const name = (document.getElementById("disc-cm-name") || {}).value.trim() || "common-env-middleware";
  _discStatus(t("cm_cred_running"));
  fetch("/api/discover/k8s-configmap-credentials", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ namespace: ns, name, apply: false }),
  }).then(r => r.json()).then(d => {
    if (!d.ok) { _discStatus(""); alert(d.error || t("slowsql_error")); return; }
    const found = (d.extracted || []).filter(x => x.type).map(x => `${x.type}:${x.port || "?"}`).join(", ");
    _discStatus(t("cm_cred_done") + `（${d.configmap}，扫描 ${d.keys_scanned} 项，命中: ${found || "无"}）`);
    _renderPendingCredentials(d.pending || [], "configmap");
    renderCredEditor();
  }).catch(e => { _discStatus(""); alert(String(e.message || e)); });
}

// 展示待人工确认的凭据清单；确认后才写入配置
let _pendingCreds = [];
function _renderPendingCredentials(list, source) {
  _pendingCreds = list || [];
  const box = document.getElementById("disc-pending-cred-box");
  if (!box) return;
  if (!_pendingCreds.length) { box.style.display = "none"; box.innerHTML = ""; return; }
  box.style.display = "block";
  const rows = _pendingCreds.map((x, i) => `<tr>
      <td>${_escH(x.kind === "database" ? "数据库/" + _escH(x.type) : "中间件/" + _escH(_compTypeLabel(x.type)))}</td>
      <td>${_escH(x.host)}${x.port ? ":" + _escH(x.port) : ""}</td>
      <td>${_escH(x.username || "")}</td>
      <td><input type="password" id="pend-pwd-${i}" value="${_escH(x.password || "")}" style="width:120px;padding:3px 6px;border:1px solid #d1d5db;border-radius:6px;"></td>
      <td style="font-size:11px;color:#6b7280;">${_escH(x.from || "")}</td>
      <td><input type="checkbox" id="pend-chk-${i}" checked></td>
    </tr>`).join("");
  box.innerHTML = `<div style="font-size:13px;font-weight:600;color:#b45309;margin-bottom:6px;">${_escH(t("cred_pending_title"))}（${_pendingCreds.length}）</div>
    <div style="max-height:220px;overflow:auto;">
      <table class="data-table" style="width:100%;">
        <thead><tr><th>类别</th><th>地址</th><th>用户名</th><th>密码</th><th>来源</th><th style="width:40px;">${_escH(t("cred_pending_use"))}</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div style="margin-top:8px;display:flex;gap:8px;">
      <button type="button" class="btn-inspect" onclick="confirmPendingCredentials()">${_escH(t("cred_confirm_write"))}</button>
      <button type="button" class="btn-del" onclick="_pendingCreds=[];_renderPendingCredentials([], '');">${_escH(t("cred_pending_ignore"))}</button>
    </div>`;
}

function confirmPendingCredentials() {
  const items = [];
  _pendingCreds.forEach((x, i) => {
    const chk = document.getElementById("pend-chk-" + i);
    const pwd = document.getElementById("pend-pwd-" + i);
    if (chk && chk.checked) {
      items.push({ kind: x.kind, type: x.type, host: x.host, port: x.port,
                   username: x.username, password: pwd ? pwd.value : x.password });
    }
  });
  if (!items.length) { alert(t("cred_pending_none")); return; }
  fetch("/api/discover/apply-credentials", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items }),
  }).then(r => r.json()).then(d => {
    if (!d.ok) { alert(d.error || t("slowsql_error")); return; }
    _pendingCreds = [];
    _renderPendingCredentials([], "");
    _discStatus(t("cred_confirm_done") + `（写入 ${d.applied_count} 项）`);
    renderCredEditor();
    if (typeof loadConfigDatabases === "function") loadConfigDatabases();
    if (typeof loadConfigComponents === "function") loadConfigComponents();
  }).catch(e => alert(String(e.message || e)));
}

function renderCredEditor() {
  const sec = document.getElementById("disc-cred-section");
  if (!sec) return;
  Promise.all([
    fetch("/api/config/components").then(r => r.json()),
    fetch("/api/config/databases").then(r => r.json()),
  ]).then(([comps, dbs]) => {
    const dbTypes = ["mysql", "postgresql", "redis"];
    const rows = [];
    // 数据库类：只从数据库配置取（MySQL/PG/Redis 等），深度检查随数据库巡检执行
    (Array.isArray(dbs) ? dbs : []).forEach(x => {
      if (!x.password) {
        rows.push({ kind: "database", id: x.host + ":" + x.port, name: x.host, type: x.type,
                    host: x.host, port: x.port, username: x.username || "", got: false });
      }
    });
    // 其余组件（ES/Nacos/Nginx/RocketMQ/XXL-JOB/EMQX/Cassandra/Kafka）归入中间件类别
    (Array.isArray(comps) ? comps : []).forEach(c => {
      if (dbTypes.includes(c.type)) return;
      if (!c.password) {
        rows.push({ kind: "middleware", id: c.id, name: c.name, type: c.type,
                    host: c.host, port: c.port, username: c.username || "", got: false,
                    need_ssh: (c.type === "cassandra" || c.type === "kafka") });
      }
    });
    credRows = rows;
    const tbody = document.getElementById("disc-cred-tbody");
    if (!rows.length) { sec.style.display = "none"; return; }
    sec.style.display = "block";
    if (tbody) {
      tbody.innerHTML = rows.map((r, i) => `
        <tr>
          <td>${_escH(r.name)}${r.port ? ":" + _escH(r.port) : ""}</td>
          <td>${r.kind === "database" ? "数据库/" + _escH(r.type) : "中间件/" + _escH(_compTypeLabel(r.type))}
            ${r.need_ssh ? `<div style="font-size:11px;color:#b45309;">${_escH(t("cred_ssh_hint"))}</div>` : ""}</td>
          <td><input type="text" id="cred-user-${i}" value="${_escH(r.username)}" style="width:130px;padding:4px 8px;border:1px solid #d1d5db;border-radius:6px;"></td>
          <td><input type="password" id="cred-pwd-${i}" placeholder="${_escH(t("cred_pwd_ph"))}" style="width:150px;padding:4px 8px;border:1px solid #d1d5db;border-radius:6px;"></td>
        </tr>`).join("");
    }
  }).catch(e => console.error(e));
}

function saveCredEntries() {
  const jobs = [];
  credRows.forEach((r, i) => {
    const u = (document.getElementById("cred-user-" + i) || {}).value || "";
    const pw = (document.getElementById("cred-pwd-" + i) || {}).value || "";
    if (!u && !pw) return;
    if (r.kind === "database") {
      jobs.push(fetch("/api/config/databases", {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ old_host: r.host, old_port: r.port, host: r.host,
                               port: r.port, username: u, password: pw, type: r.type }),
      }));
    } else {
      jobs.push(fetch("/api/config/components", {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: r.id, username: u, password: pw }),
      }));
    }
  });
  if (!jobs.length) { alert(t("discover_cred_saved") + "：无修改"); return; }
  Promise.allSettled(jobs).then(() => {
    alert(t("discover_cred_saved"));
    renderCredEditor();
    if (typeof loadConfigDatabases === "function") loadConfigDatabases();
    if (typeof loadConfigComponents === "function") loadConfigComponents();
  });
}

// ---------- 组件巡检 ----------
function _escH(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function _compTypeLabel(ty) {
  const names = {
    mysql: "MySQL", postgresql: "PostgreSQL", redis: "Redis", elasticsearch: "Elasticsearch",
    nacos: "Nacos", nginx: "Nginx", rocketmq: "RocketMQ", "xxl-job": "XXL-JOB",
    emqx: "EMQX", cassandra: "Cassandra",
  };
  return names[ty] || ty;
}

function _statusPill(st) {
  if (st === "正常") return `<span class="status-pill status-pill--ok">正常</span>`;
  if (st === "警告") return `<span class="status-pill status-pill--warning">警告</span>`;
  if (st === "异常") return `<span class="status-pill status-pill--warn">异常</span>`;
  return `<span class="status-pill" style="background:#f3f4f6;color:#6b7280;">${_escH(st || "手动")}</span>`;
}

function renderComponentTable(switchVisibleTable = true) {
  const d = lastComponentData;
  if (!d || !Array.isArray(d)) return;
  const abnormalFirst = statusSortComponent === "abnormal_first";
  const sorted = d.slice().sort((a, b) => {
    const aAb = a.status === "异常";
    const bAb = b.status === "异常";
    if (aAb === bAb) return 0;
    return abnormalFirst ? (bAb ? 1 : -1) : (aAb ? 1 : -1);
  });
  // 组件巡检区块随数据有无显隐（挂在中间件页下方）
  const wrap = document.getElementById("component-subsection");
  if (wrap) wrap.style.display = sorted.length ? "block" : "none";
  const sortIcon = abnormalFirst ? "↓" : "↑";
  let html = `<tr>
    <th>${t("th_comp_name")}</th>
    <th>${t("th_comp_type")}</th>
    <th>${t("th_comp_target")}</th>
    <th>${t("th_comp_items")}</th>
    <th class="sortable sort-by-status" onclick="toggleStatusSort('component')" title="${t("status_sort_tip")}">${t("th_host_status")} <span class="sort-arrow">${sortIcon}</span></th>
  </tr>`;
  if (!sorted.length) {
    html += `<tr><td colspan="5" style="text-align:center;padding:40px;color:#6b7280;">${t("empty_table_msg")}</td></tr>`;
  } else {
    sorted.forEach(c => {
      const items = c.items || [];
      const itemHtml = items.length
        ? items.map(it =>
            `<div style="margin:2px 0;">${_statusPill(it.status)} <span title="${_escH(it.detail)}">${_escH(it.name)}${it.detail ? ` <span style="color:#9ca3af;font-size:11px;" title="${_escH(it.detail)}">ℹ</span>` : ""}</span></div>`
          ).join("")
        : `<span style="color:#9ca3af;">${_escH(c.error || "-")}</span>`;
      const target = `${_escH(c.host || "")}${c.port ? ":" + _escH(c.port) : ""}`;
      html += `<tr onclick="showComponentDetail('${_escH(c.id || "")}')">
        <td>${_escH(c.name)}</td>
        <td>${_escH(_compTypeLabel(c.type))}</td>
        <td>${target}</td>
        <td style="max-width:420px;">${itemHtml}</td>
        <td>${_statusPill(c.status)}</td>
      </tr>`;
    });
  }
  const el = document.getElementById("component-table");
  if (el) el.innerHTML = html;
}

function showComponentDetail(id) {
  const c = (lastComponentData || []).find(x => (x.id || "") === id);
  if (!c) return;
  const modal = document.getElementById("host-detail-modal");
  const title = document.getElementById("modal-title");
  const body = document.getElementById("modal-body");
  if (!modal || !body) return;
  title.innerText = `${c.name}（${_compTypeLabel(c.type)}）`;
  const rows = (c.items || []).map(it => `
    <tr><td>${_escH(it.name)}</td><td>${_statusPill(it.status)}</td><td>${_escH(it.detail || "-")}</td></tr>
  `).join("");
  body.innerHTML = `
    <div class="detail-section">
      <div class="detail-section-title">${_escH(c.host || "")}${c.port ? ":" + _escH(c.port) : ""} · ${_statusPill(c.status)}</div>
      ${c.error ? `<div class="alert-item alert-error"><span>${_escH(c.error)}</span></div>` : ""}
      <div class="config-table-wrap" style="overflow-x:auto;">
        <table class="data-table" style="width:100%;">
          <thead><tr><th>${t("th_comp_items")}</th><th>${t("item_status") || "结果"}</th><th>${t("comp_detail") || "说明"}</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="3" style="color:#9ca3af;">-</td></tr>`}</tbody>
        </table>
      </div>
    </div>`;
  modal.style.display = "flex";
}

function loadComponents(showLoadingIndicator = false) {
  if (showLoadingIndicator) showLoading();
  fetch("/api/components")
    .then(r => r.json())
    .then(data => {
      lastComponentData = Array.isArray(data) ? data : [];
      renderComponentTable();
      hideLoading();
    })
    .catch(e => { console.error(e); hideLoading(); });
}

// ---------- 组件配置管理 ----------
function loadConfigComponents() {
  fetch("/api/config/components").then(r => r.json()).then(list => {
    const tbody = document.getElementById("config-comp-tbody");
    if (!tbody) return;
    tbody.innerHTML = (Array.isArray(list) ? list : []).map(x =>
      `<tr>
        <td>${_escH(x.name)}</td>
        <td>${_escH(_compTypeLabel(x.type))}</td>
        <td>${_escH(x.host)}${x.port ? ":" + _escH(x.port) : ""}</td>
        <td>${x.enabled ? "✔" : "✘"}</td>
        <td>
          <button type="button" class="btn-edit" onclick="configEditComponent('${_escH(x.id)}')">${t("comp_edit")}</button>
          <button type="button" class="btn-del" onclick="configDeleteComponent('${_escH(x.id)}')">${t("config_delete")}</button>
        </td>
      </tr>`
    ).join("") || `<tr><td colspan='6' style='color:#9ca3af;'>${t("config_empty")}</td></tr>`;
  }).catch(e => console.error(e));
}

function _compFormRead() {
  const extraRaw = (document.getElementById("cfg-comp-extra") || {}).value || "";
  let extra = {};
  if (extraRaw.trim()) {
    try { extra = JSON.parse(extraRaw); } catch (e) { alert(t("comp_extra_invalid")); extra = {}; }
  }
  const manualRaw = (document.getElementById("cfg-comp-manual") || {}).value || "";
  const manual_items = manualRaw.split(/\n/).map(l => l.trim()).filter(Boolean).map(l => {
    const [n, note] = l.split("|");
    return { name: (n || "").trim(), note: (note || "").trim() };
  }).filter(x => x.name);
  return {
    name: (document.getElementById("cfg-comp-name") || {}).value.trim(),
    type: (document.getElementById("cfg-comp-type") || {}).value,
    host: (document.getElementById("cfg-comp-host") || {}).value.trim(),
    port: (document.getElementById("cfg-comp-port") || {}).value.trim(),
    username: (document.getElementById("cfg-comp-user") || {}).value.trim(),
    password: (document.getElementById("cfg-comp-pwd") || {}).value.trim(),
    ssh_user: (document.getElementById("cfg-comp-ssh-user") || {}).value.trim(),
    ssh_password: (document.getElementById("cfg-comp-ssh-pwd") || {}).value.trim(),
    ssh_port: (document.getElementId("cfg-comp-ssh-port") || {}).value.trim(),
    enabled: true,
    extra, manual_items,
  };
}

function _compFormClear() {
  ["cfg-comp-name", "cfg-comp-host", "cfg-comp-port", "cfg-comp-user", "cfg-comp-pwd",
   "cfg-comp-ssh-user", "cfg-comp-ssh-pwd", "cfg-comp-ssh-port",
   "cfg-comp-extra", "cfg-comp-manual"]
    .forEach(id => { const el = document.getElementById(id); if (el) el.value = ""; });
  editingComponentId = "";
  const btn = document.getElementById("cfg-comp-add-btn");
  if (btn) {
    btn.innerText = t("config_add");
    btn.setAttribute("onclick", "configAddComponent()");
  }
}

function configAddComponent() {
  const payload = _compFormRead();
  if (!payload.name) { alert(t("config_err_ip_required")); return; }
  fetch("/api/config/components", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items: [payload] }) })
    .then(r => r.json()).then(data => {
      if (data.ok) { loadConfigComponents(); _compFormClear(); alert(t("comp_added")); }
      else alert(data.error || "添加失败");
    }).catch(e => alert(e.message));
}

function configEditComponent(id) {
  fetch("/api/config/components").then(r => r.json()).then(list => {
    const x = (list || []).find(y => y.id === id);
    if (!x) return;
    editingComponentId = id;
    const set = (vid, v) => { const el = document.getElementById(vid); if (el) el.value = v == null ? "" : v; };
    set("cfg-comp-name", x.name);
    set("cfg-comp-type", x.type);
    set("cfg-comp-host", x.host);
    set("cfg-comp-port", x.port);
    set("cfg-comp-user", x.username);
    set("cfg-comp-pwd", x.password);
    set("cfg-comp-ssh-user", x.ssh_user);
    set("cfg-comp-ssh-pwd", x.ssh_password);
    set("cfg-comp-ssh-port", x.ssh_port);
    set("cfg-comp-extra", Object.keys(x.extra || {}).length ? JSON.stringify(x.extra) : "");
    set("cfg-comp-manual", (x.manual_items || []).map(m => `${m.name}|${m.note || ""}`).join("\n"));
    const btn = document.getElementById("cfg-comp-add-btn");
    if (btn) {
      btn.innerText = t("comp_update");
      btn.setAttribute("onclick", "configUpdateComponent()");
    }
  }).catch(e => alert(e.message));
}

function configUpdateComponent() {
  if (!editingComponentId) { configAddComponent(); return; }
  const payload = _compFormRead();
  if (!payload.name) { alert(t("config_err_ip_required")); return; }
  fetch("/api/config/components", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: editingComponentId, ...payload }) })
    .then(r => r.json()).then(data => {
      if (data.ok) { loadConfigComponents(); _compFormClear(); alert(t("comp_updated")); }
      else alert(data.error || "更新失败");
    }).catch(e => alert(e.message));
}

function configDeleteComponent(id) {
  if (!confirm(t("comp_confirm_delete"))) return;
  fetch("/api/config/components", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids: [id] }) })
    .then(r => r.json()).then(data => { if (data.ok) loadConfigComponents(); else alert(data.error); }).catch(e => alert(e.message));
}

// ---------- 自动探测 ----------
function openDiscoverModal() {
  const modal = document.getElementById("discover-modal");
  if (!modal) return;
  modal.style.display = "flex";
  try {
    renderDiscResults();
  } catch (e) {
    console.error("renderDiscResults 失败", e);
  }
}

function closeDiscoverModal() {
  const modal = document.getElementById("discover-modal");
  if (modal) modal.style.display = "none";
}

function _discStatus(msg) {
  const el = document.getElementById("disc-status");
  if (el) el.innerText = msg || "";
}

function runDiscover(kind) {
  const targets = (document.getElementById("disc-targets") || {}).value.trim();
  if (kind !== "k8s" && !targets) { alert(t("discover_need_targets")); return; }
  _discStatus(t("discover_running"));
  const sshPort = (document.getElementById("disc-ssh-port") || {}).value.trim() || 22;
  const sshUser = (document.getElementById("disc-ssh-user") || {}).value.trim() || "root";
  const sshPwd = (document.getElementById("disc-ssh-pwd") || {}).value;
  let p;
  if (kind === "auto") {
    p = fetch("/api/discover/auto", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets, ssh_port: sshPort, username: sshUser, password: sshPwd }),
    }).then(r => r.json()).then(d => {
      if (d.error) throw new Error(d.error);
      discResults = { kind: "auto", auto: d };
    });
  } else if (kind === "hosts") {
    p = fetch("/api/discover/ssh", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets, port: sshPort, username: sshUser, password: sshPwd }),
    }).then(r => r.json()).then(d => {
      if (d.error) throw new Error(d.error);
      discResults = { kind: "hosts", hosts: d.results || [], services: [], k8s: [] };
    });
  } else if (kind === "services") {
    p = fetch("/api/discover/scan", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets, ports: (document.getElementById("disc-ports") || {}).value.trim() }),
    }).then(r => r.json()).then(d => {
      if (d.error) throw new Error(d.error);
      discResults = { kind: "services", hosts: [], services: d.results || [], k8s: [] };
    });
  } else {
    p = fetch("/api/discover/k8s", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets, port: sshPort, username: sshUser, password: sshPwd }),
    }).then(r => r.json()).then(d => {
      if (d.error) throw new Error(d.error);
      discResults = { kind: "k8s", hosts: [], services: [], k8s: d.results || [] };
    });
  }
  p.then(() => {
    _discStatus("");
    renderDiscResults();
    if (kind === "auto") {
      renderCredEditor();
      // 同步刷新配置管理中的主机/中间件/数据库/组件列表
      if (typeof loadConfigHosts === "function") loadConfigHosts();
      if (typeof loadConfigMiddleware === "function") loadConfigMiddleware();
      if (typeof loadConfigDatabases === "function") loadConfigDatabases();
      if (typeof loadConfigComponents === "function") loadConfigComponents();
    }
  }).catch(e => { _discStatus(""); alert(e.message); });
}

function renderDiscResults() {
  const tbody = document.getElementById("disc-tbody");
  const importRow = document.getElementById("disc-import-row");
  if (!tbody) return;
  let rows = "";
  if (discResults.kind === "auto") {
    importRow && (importRow.style.display = "none");
    const d = discResults.auto || {};
    const imp = d.imported || {};
    const det = d.details || {};
    const summaryText = `${t("discover_btn_auto")} ✔ ${t("config_tab_hosts")} ${imp.hosts || 0} · ${t("config_tab_middleware")} ${(imp.middleware || 0) + (imp.components || 0)} · ${t("config_tab_databases")} ${imp.databases || 0} · K8S ${imp.k8s || 0}`;
    const flat = [];
    (det.hosts || []).forEach(x => flat.push(["主机", x.ip, "", (x.name || "") + (x.backup && (x.backup.tasks || []).length ? " · " + (x.backup.tasks[0].status === "成功" ? t("backup_ok") : t("backup_bad")) : "")]));
    (det.middleware || []).forEach(x => flat.push(["中间件", x.ip, x.port, x.name || ""]));
    (det.databases || []).forEach(x => flat.push(["数据库", x.host, x.port, (x.type || "") + "（密码待补填）"]));
    (det.components || []).forEach(x => flat.push(["中间件", x.host, x.port, `${_compTypeLabel(x.type) || x.type || ""}（${x.name || ""}）`]));
    (det.k8s || []).forEach(x => flat.push(["K8S", x.from || "", "", "集群: " + (x.name || "")]));
    (det.failed || []).forEach(x => flat.push(["失败", x.ip, "", x.error || ""]));
    rows = `<tr><td colspan="5" style="text-align:center;font-weight:600;color:#15803d;background:#ecfdf3;">${_escH(summaryText)}</td></tr>`;
    rows += `<tr><td colspan="5" style="font-size:12px;color:#6b7280;background:#f8fafc;">${_escH(t("discover_dest_hint"))}</td></tr>`;
    if (flat.length) {
      rows += flat.map(r => `
        <tr>
          <td style="text-align:center;">✔</td>
          <td>${_escH(r[1])}</td>
          <td>${_escH(r[2] || "-")}</td>
          <td>${_escH(r[0])}</td>
          <td>${_escH(r[3] || "-")}</td>
        </tr>`).join("");
    } else {
      rows += `<tr><td colspan="5" style="color:#9ca3af;">${t("discover_none")}</td></tr>`;
    }
  } else if (discResults.kind === "hosts") {
    importRow && (importRow.style.display = "none");
    rows = (discResults.hosts || []).map(x => `
      <tr>
        <td><input type="checkbox" class="disc-cb" data-ip="${_escH(x.ip)}" ${x.ok ? "checked" : ""} ${x.ok ? "" : "disabled"}></td>
        <td>${_escH(x.ip)}</td>
        <td>${_escH(x.port || 22)}</td>
        <td>${x.ok ? "SSH 可登录" : "不可用"}</td>
        <td>${_escH(x.hostname || "")}${x.os ? " · " + _escH(x.os) : ""}${x.error ? ` <span style="color:#b91c1c;">${_escH(x.error)}</span>` : ""}
          ${x.backup ? _backupCellHtml(x.backup) : ""}</td>
      </tr>`);
    if (!(discResults.hosts || []).length) rows = `<tr><td colspan="5" style="color:#9ca3af;">${t("discover_none")}</td></tr>`;
  } else if (discResults.kind === "services") {
    importRow && (importRow.style.display = "flex");
    rows = (discResults.services || []).map(x => `
      <tr>
        <td><input type="checkbox" class="disc-cb" data-ip="${_escH(x.ip)}" data-port="${_escH(x.port)}" data-service="${_escH(x.service)}" checked></td>
        <td>${_escH(x.ip)}</td>
        <td>${_escH(x.port)}</td>
        <td>${_escH(x.service)}</td>
        <td>开放</td>
      </tr>`);
    if (!(discResults.services || []).length) rows = `<tr><td colspan="5" style="color:#9ca3af;">${t("discover_none")}</td></tr>`;
  } else if (discResults.kind === "k8s") {
    importRow && (importRow.style.display = "none");
    const files = discResults.k8s || [];
    rows = files.map(f => (f.clusters || []).map(c => `
      <tr>
        <td><input type="checkbox" class="disc-cb-k8s" data-path="${_escH(f.path)}" data-name="${_escH(c.name || "")}" data-host="${_escH(f.host || "")}" checked></td>
        <td>${_escH(f.host || "本机")}</td>
        <td>-</td>
        <td>${_escH(c.name || "(未命名集群)")}</td>
        <td>${_escH(c.server || "")} <button type="button" class="btn-edit" onclick="importK8sFile('${_escH(f.path)}','${_escH(c.name || "")}','${_escH(f.host || "")}')">${t("discover_k8s_import")}</button></td>
      </tr>`).join("")).join("");
    if (!rows) rows = `<tr><td colspan="5" style="color:#9ca3af;">${t("discover_k8s_none")}</td></tr>`;
  }
  tbody.innerHTML = rows;
}

function importK8sFile(path, name, host) {
  fetch("/api/discover/import", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      kind: "k8s", path, name, host: host || "",
      port: (document.getElementById("disc-ssh-port") || {}).value.trim() || 22,
      username: (document.getElementById("disc-ssh-user") || {}).value.trim() || "root",
      password: (document.getElementById("disc-ssh-pwd") || {}).value,
    }),
  }).then(r => r.json()).then(d => {
    if (d.ok) { alert((t("discover_imported") || "").replace("{0}", d.imported) + (d.hint ? "\n" + d.hint : "")); }
    else alert(d.error || "导入失败");
  }).catch(e => alert(e.message));
}

function importSelected() {
  const kindSel = document.getElementById("disc-import-kind");
  const kind = kindSel ? kindSel.value : "middleware";
  const items = [];
  document.querySelectorAll(".disc-cb:checked").forEach(cb => {
    items.push({
      ip: cb.getAttribute("data-ip"),
      port: cb.getAttribute("data-port") || 22,
      service: cb.getAttribute("data-service") || "",
      username: (document.getElementById("disc-ssh-user") || {}).value.trim(),
    });
  });
  if (!items.length) { alert(t("discover_none")); return; }
  fetch("/api/discover/import", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind, items }),
  }).then(r => r.json()).then(d => {
    if (d.ok) { alert((t("discover_imported") || "").replace("{0}", d.imported) + (d.hint ? "\n" + d.hint : "")); }
    else alert(d.error || "导入失败");
  }).catch(e => alert(e.message));
}
