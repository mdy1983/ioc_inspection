# -*- coding: utf-8 -*-
"""《中间件巡检表》清单（已按用户要求清理：全部自动化、频率每7天可配置）。"""

CHECKLIST = [
    {
        "no": 1, "middleware": 'Redis', "dimension": '可用性', "name": '服务存活与响应',
        "method": 'redis-cli -h <host> -p <port> -a <pwd> PING；容器环境 docker exec -it redis redis-cli ping', "standard": '返回 PONG；连续 3 次无超时（响应 < 10ms）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 2, "middleware": 'Redis', "dimension": '可靠性', "name": '主从复制状态与延迟',
        "method": 'INFO replication 查看 role、master_link_status、master_last_io_seconds_ago、slave_repl_offset 差值', "standard": 'master_link_status:up；从节点延迟 < 10s 且复制 offset 差 < 1MB；至少 1 主 1 从或哨兵 3 节点', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 3, "middleware": 'Redis', "dimension": '容量', "name": '内存使用率',
        "method": 'INFO memory 取 used_memory 与 maxmemory 计算占比；redis-cli info memory | grep human', "standard": '使用率 < 70% 为正常；70%~80% 预警；> 80% 需扩容或清理；must 设置 maxmemory', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 4, "middleware": 'Redis', "dimension": '性能', "name": '内存碎片率',
        "method": 'INFO memory 查看 mem_fragmentation_ratio、allocator_frag_ratio', "standard": '1.0 ~ 1.5 正常；1.5 ~ 2 观察；> 2 需处理；< 1 说明发生 swap，风险高', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 5, "middleware": 'Redis', "dimension": '容量', "name": 'Key 数量与过期策略',
        "method": 'DBSIZE、INFO keyspace、INFO stats 观察 evicted_keys、expired_keys 增量；抽样 TTL', "standard": 'dbsize 日环比波动 < 20%；evicted_keys 增量接近 0；无 TTL 的 key 占比可控（缓存类应 100% 设 TTL）', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 6, "middleware": 'Redis', "dimension": '性能', "name": '连接数与阻塞连接',
        "method": 'INFO clients 查看 connected_clients、blocked_clients、rejected_connections；CLIENT LIST 统计来源 IP', "standard": 'connected_clients < maxclients 的 70%；blocked_clients 稳定（BLPOP 等业务除外）；rejected_connections 增量为 0', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 7, "middleware": 'Redis', "dimension": '性能', "name": '缓存命中率',
        "method": 'INFO stats 计算 keyspace_hits / (keyspace_hits + keyspace_misses)', "standard": '缓存型业务 > 90%；一般业务 > 80%；命中率日环比下降不超过 10 个百分点', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 8, "middleware": 'Redis', "dimension": '性能', "name": '慢查询',
        "method": 'SLOWLOG GET 10、SLOWLOG LEN；配置 slowlog-log-slower-than=10000（10ms）', "standard": '慢查询条数增量可控；无 > 50ms 的命令；无 KEYS *、HGETALL 大 hash、SMEMBERS 大集合等危险命令', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 9, "middleware": 'Redis', "dimension": '可靠性', "name": 'RDB 持久化状态',
        "method": 'INFO persistence 查看 rdb_last_bgsave_status、rdb_last_save_time、rdb_changes_since_last_save、rdb_bgsave_in_progress', "standard": 'rdb_last_bgsave_status:ok；rdb_last_save_time 距今 < 24h（按 save 策略）；rdb_bgsave_in_progress:0', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 10, "middleware": 'Redis', "dimension": '可靠性', "name": 'AOF 持久化状态',
        "method": 'INFO persistence 查看 aof_enabled、aof_last_bgrewrite_status、aof_last_write_status、aof_current_size', "standard": '开启 AOF 时 bgrewrite 与 write 均为 ok；AOF 文件大小稳定（重写后回落）；appendfsync everysec 或 no（按 RPO 要求）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 11, "middleware": 'Redis', "dimension": '性能', "name": '大 Key / 热 Key',
        "method": 'redis-cli --bigkeys -a <pwd>；redis-cli --hotkeys（需 LFU 策略）；MEMORY USAGE <key> 抽样', "standard": '单个 String < 10MB，集合类元素数 < 1 万（按业务定）；热 key QPS 不集中在单分片/单节点', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 12, "middleware": 'Redis', "dimension": '可靠性', "name": '集群 / 哨兵状态',
        "method": 'cluster info 查看 cluster_state、cluster_slots_assigned、cluster_known_nodes；sentinel master <name> 查看 flags、num-slaves、num-other-sentinels', "standard": 'cluster_state:ok；cluster_slots_assigned:16384；master 有 ≥ 1 从；哨兵 ≥ 3 且 quorum 正常，无 s_down/o_down', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 13, "middleware": 'Redis', "dimension": '资源', "name": 'CPU 与线程负载',
        "method": 'INFO cpu；top -Hp <pid>；观察 instantaneous_ops_per_sec 与单核占用', "standard": '单实例 CPU < 70%（预留突发）；无长期 100% 单核；fork 子进程短时高 CPU 属正常', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 14, "middleware": 'Redis', "dimension": '可用性', "name": '网络与吞吐',
        "method": 'INFO stats 查看 instantaneous_ops_per_sec、total_net_input_bytes/total_net_output_bytes 增量；网卡 iftop/sar -n DEV', "standard": '网络带宽使用 < 链路 60%；P99 命令延迟 < 10ms（同机房）；无丢包与重传', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 15, "middleware": 'Redis', "dimension": '安全', "name": '访问控制与危险命令',
        "method": '检查 requirepass、bind、protected-mode、rename-command；redis-cli CONFIG GET 核对；扫描 6379 是否公网暴露', "standard": '必须设置强密码；bind 内网地址；protected-mode yes；禁用/重命名 FLUSHALL、CONFIG、KEYS；禁止公网直接暴露', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 16, "middleware": 'Redis', "dimension": '资源', "name": '磁盘空间与日志',
        "method": 'df -h 查看 RDB/AOF 目录；du -sh dump.rdb appendonly.aof；grep -Ei "error|warning|fork|oom" redis.log', "standard": '数据盘使用率 < 80%；无 fork 失败、OOM、持久化失败、AOF 重写异常日志', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 17, "middleware": 'Redis', "dimension": '配置', "name": '版本与配置基线一致性',
        "method": 'INFO server 查 redis_version；各节点 CONFIG GET 关键参数比对（maxmemory、maxmemory-policy、appendonly、timeout、tcp-keepalive）', "standard": '版本统一（集群内一致）；关键参数各节点一致；有变更记录；版本无已知高危漏洞', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 18, "middleware": 'Nacos', "dimension": '可用性', "name": '服务端健康检查',
        "method": 'curl -s http://<ip>:8848/nacos/v1/console/health/readiness、/liveness；查看返回 code 与 HTTP 状态', "standard": 'HTTP 200 且 body 为 UP/ok；连续 3 次正常；启动耗时无异常增长', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 19, "middleware": 'Nacos', "dimension": '可靠性', "name": '集群节点与选举状态',
        "method": 'curl /nacos/v1/ns/operator/metrics；curl /nacos/v1/ns/raft/state（2.x）；curl /nacos/v1/ns/instance/list?serviceName=nacos 查节点', "standard": '集群节点数与规划一致且全部 UP；Raft leader 唯一、term 稳定无频繁切换；无 nodes 掉线', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 20, "middleware": 'Nacos', "dimension": '可靠性', "name": '服务注册实例与健康比例',
        "method": 'curl /nacos/v1/ns/catalog/services；curl /nacos/v1/ns/instance/list?serviceName=<svc>；观察 healthy 与 enabled 字段', "standard": '关键服务实例数符合预期；不健康实例占比 < 5%；无大量 ephemeral 临时实例堆积', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 21, "middleware": 'Nacos', "dimension": '可靠性', "name": '配置中心推送与变更',
        "method": 'curl /nacos/v1/cs/configs?search=accurate&dataId=<id>&group=<group>；对比各节点配置内容 MD5；查看 config-server 日志推送记录', "standard": '配置在各节点一致；变更后 5s 内客户端生效；无推送失败堆积', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 22, "middleware": 'Nacos', "dimension": '性能', "name": 'JVM 堆与 GC',
        "method": 'jstat -gcutil <pid> 1000 10；jmap -histo:live 抽样；查看 GC 日志', "standard": '堆使用 < 70%；Full GC < 1 次/小时，单次 STW < 200ms；老年代无持续增长', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 23, "middleware": 'Nacos', "dimension": '性能', "name": '数据库连接池与慢 SQL',
        "method": '查看 application.properties 中 db.url、db.pool.config；监控 HikariCP active/idle/pending；数据库侧慢查询日志', "standard": '连接池使用率 < 70%，无 pending 等待；慢 SQL（> 1s）为 0；MySQL 主从延迟 < 1s', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 25, "middleware": 'Nacos', "dimension": '资源', "name": 'CPU、磁盘与日志',
        "method": 'top、df -h、du -sh logs；grep -Ei "error|exception|timeout" nacos.log、naming-server.log、config-server.log', "standard": 'CPU < 70%；磁盘 < 80%；日志无 ERROR/Exception 堆积；日志按天轮转且保留 ≥ 7 天', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 26, "middleware": 'Nacos', "dimension": '安全', "name": '鉴权与默认口令',
        "method": '核对 nacos.core.auth.enabled、token.secret.key、默认 nacos/nacos 账号是否修改；检查 8848 是否公网可达', "standard": '生产开启鉴权；token.secret.key 为自定义强密钥且各节点一致；默认口令已修改；仅内网访问', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 27, "middleware": 'Nacos', "dimension": '配置', "name": '配置基线一致性',
        "method": '逐节点 diff conf/application.properties、cluster.conf；核对 JVM 启动参数（startup.sh）与版本号', "standard": '各节点配置一致（除本机 IP）；JVM 参数一致；版本统一，无混部', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 28, "middleware": 'Kafka', "dimension": '可用性', "name": 'Broker 在线与注册',
        "method": 'kafka-broker-api-versions.sh --bootstrap-server <ip>:9092；zookeeper-shell.sh <zk>:2181 ls /brokers/ids；JMX ActiveControllerCount', "standard": '所有 broker 可连通且 ApiVersions 正常返回；ZK /brokers/ids 节点数与规划一致；无 broker 掉线', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 29, "middleware": 'Kafka', "dimension": '可靠性', "name": 'Controller 唯一性',
        "method": 'JMX kafka.controller:type=KafkaController,name=ActiveControllerCount；ZK get /controller', "standard": 'ActiveControllerCount 全集群合计恰好为 1；controller epoch 无频繁切换', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 30, "middleware": 'Kafka', "dimension": '可靠性', "name": '副本不同步（URP）与离线分区',
        "method": 'JMX UnderReplicatedPartitions、OfflinePartitionsCount；kafka-topics.sh --describe --under-replicated-partitions', "standard": 'UnderReplicatedPartitions = 0；OfflinePartitionsCount = 0；ISR 收缩事件无持续发生', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 31, "middleware": 'Kafka', "dimension": '可靠性', "name": '分区 Leader 与副本分布',
        "method": 'kafka-topics.sh --describe 统计各 broker leader 数；kafka-preferred-replica-election.sh 前后对比', "standard": '各 broker leader 数量偏差 < 10%；副本分布均匀；无单 broker 承载过多 leader', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 32, "middleware": 'Kafka', "dimension": '可靠性', "name": '消息堆积与消费 Lag',
        "method": 'kafka-consumer-groups.sh --bootstrap-server <ip>:9092 --describe --group <group>；观察 LAG、CURRENT-OFFSET 增量', "standard": 'Lag 稳定在低位且无持续增长；消费速率 ≥ 生产速率；单分区 Lag < 10 万（按业务定）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 33, "middleware": 'Kafka', "dimension": '可靠性', "name": '消费组状态与 Rebalance',
        "method": 'kafka-consumer-groups.sh --describe 查看 STATE；JMX/日志统计 rebalance 次数；consumer 日志 CooperativeStickyAssignor', "standard": '消费组状态 Stable；无频繁 rebalance（< 1 次/小时）；无 Empty 状态的僵尸组', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 34, "middleware": 'Kafka', "dimension": '容量', "name": '磁盘使用与日志目录',
        "method": 'df -h 各 log.dirs 所在盘；du -sh /data/kafka-logs；JMX LogDirOfflinePartitions、磁盘余量', "standard": '磁盘使用率 < 75%（预留 segment 滚动空间）；各盘容量均衡；单目录不倾斜 > 10%', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 35, "middleware": 'Kafka', "dimension": '性能', "name": '请求处理与延迟',
        "method": 'JMX RequestHandlerAvgIdlePercent、Produce/Fetch P99 延迟；kafka-producer-perf-test / consumer-perf-test 抽样', "standard": 'RequestHandlerAvgIdlePercent > 30%；Produce P99 < 50ms、Fetch P99 < 100ms（同机房）', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 36, "middleware": 'Kafka', "dimension": '性能', "name": 'JVM 堆与 GC',
        "method": 'jstat -gcutil <pid> 1000 10；JMX GC 时间；查看 kafkaServer-gc.log', "standard": '堆使用 < 70%；Young GC < 50ms，Full GC 基本为 0；GC 总时间占比 < 5%', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 37, "middleware": 'Kafka', "dimension": '性能', "name": '网络线程与连接数',
        "method": 'JMX NetworkProcessorAvgIdlePercent；ss -s 统计连接；观察 BytesIn/BytesOut 速率', "standard": 'NetworkProcessorAvgIdlePercent > 30%；连接数无异常增长；网络带宽 < 链路 60%', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 38, "middleware": 'Kafka', "dimension": '配置', "name": 'Topic 关键参数',
        "method": 'kafka-configs.sh --describe --entity-type topics --entity-name <topic>；核对 retention.ms、retention.bytes、segment.bytes、cleanup.policy、min.insync.replicas', "standard": '副本因子 ≥ 2（关键 ≥ 3）；min.insync.replicas ≥ 2 且与 acks=all 匹配；retention 符合业务保留要求；unclean.leader.election.enable=false', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 39, "middleware": 'Kafka', "dimension": '可用性', "name": 'KRaft / ZooKeeper 元数据集群',
        "method": 'KRaft：kafka-metadata-quorum.sh --describe --status；ZK：echo stat | nc <zk> 2181、zkServer.sh status、四字命令 ruok/mntr', "standard": 'KRaft quorum 有 leader 且 follower 同步；ZK 集群 1 leader + 多 follower，无 leader 选举；ZK 磁盘与快照正常', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 40, "middleware": 'Kafka', "dimension": '日志', "name": '服务日志与异常',
        "method": 'grep -Ei "error|exception|fatal|outofmemory" server.log controller.log；查看 state-change.log、kafka-request.log 抽样', "standard": '无持续 ERROR；无 OOM、磁盘写失败、元数据不一致、UnknownTopicOrPartition 高频报错', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 41, "middleware": 'Kafka', "dimension": '安全', "name": '访问控制与认证',
        "method": '核对 listener.security.protocol（SASL_SSL/SSL）、ACL 配置（kafka-acls.sh --list）、9092 暴露范围', "standard": '生产启用 SASL/SSL 或至少内网隔离；按业务最小权限授权；无匿名 PLAINTEXT 公网访问', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 42, "middleware": 'Kafka', "dimension": '配置', "name": '版本与集群配置一致性',
        "method": '各节点核对 server.properties（log.dirs、num.partitions、default.replication.factor、log.retention、message.max.bytes）；比对 kafka_version', "standard": '版本统一；关键参数一致；message.max.bytes 与消费者 fetch.max.bytes 匹配；变更留痕', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 43, "middleware": 'XXL-JOB', "dimension": '可用性', "name": '调度中心与执行器在线',
        "method": '调度中心「执行器管理」查看在线地址；curl 执行器 /run 健康；查库 xxl_job_registry 心跳记录', "standard": '调度中心 ≥ 1 主用（集群多节点）；所有执行器在线且心跳时间 < 30s；无失效地址残留', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 44, "middleware": 'XXL-JOB', "dimension": '可靠性', "name": '任务调度与执行成功率',
        "method": '调度中心「调度日志」按天统计 trigger_code/handle_code；SQL 统计 xxl_job_log 成功失败比例', "standard": '调度成功率 100%（trigger_code=200）；执行成功率 > 99%；失败任务均有重试或人工处理记录', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 45, "middleware": 'XXL-JOB', "dimension": '可靠性', "name": '任务超时与阻塞',
        "method": '核对任务超时时间配置、阻塞处理策略（单机串行/丢弃后续/覆盖之前）；统计执行时长分布', "standard": '执行时长 P99 不超过超时阈值；无长时间 RUNNING 的僵尸任务；阻塞策略与业务幂等匹配', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 46, "middleware": 'XXL-JOB', "dimension": '性能', "name": '调度线程池与执行线程',
        "method": '调度中心「运行报表」/ 线程监控页查看调度线程、快线程/慢线程池使用；JVM 线程 dump 抽样', "standard": '线程池使用率 < 70%；无排队等待；慢任务不占满线程池', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 47, "middleware": 'XXL-JOB', "dimension": '可靠性', "name": '触发延迟与任务积压',
        "method": '对比 trigger_time 与 handle_time 差值；统计待执行数量与队列', "standard": '触发到执行延迟 < 1s（正常负载）；无持续积压；cron 周期内任务能跑完', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 49, "middleware": 'XXL-JOB', "dimension": '配置', "name": 'Cron 表达式与任务配置',
        "method": '导出任务列表核对 cron、路由策略、分片广播、失败重试、子任务依赖', "standard": 'cron 合法且无重叠冲突；关键任务配置失败重试 ≥ 1；任务负责人与告警接收人明确', "freq": '每7天（可配置）', "risk": '低',
        "auto": True,
    },
    {
        "no": 50, "middleware": 'XXL-JOB', "dimension": '安全', "name": '访问控制与账号',
        "method": '核对 admin 默认账号密码、accessToken、调度中心访问来源；检查 8080 是否公网可达', "standard": '默认口令已修改；accessToken 为自定义强值且与执行器一致；仅内网或 VPN 访问', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 51, "middleware": 'XXL-JOB', "dimension": '资源', "name": 'JVM、CPU 与磁盘',
        "method": 'jstat -gcutil / top / df -h；查看调度中心与执行器日志 logs/xxl-job-admin.log、xxl-job-executor.log', "standard": '堆使用 < 70%；CPU < 70%；磁盘 < 80%；日志无 ERROR 堆积并按天轮转', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 52, "middleware": 'EMQX', "dimension": '可用性', "name": '节点运行状态',
        "method": 'emqx ctl status；emqx ctl broker stats；curl http://<ip>:18083/api/v5/status（需 API Key）', "standard": '节点 Running；broker 版本与规划一致；启动后无 crash dump；连续 3 次探活正常', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 53, "middleware": 'EMQX', "dimension": '可靠性', "name": '集群状态',
        "method": 'emqx ctl cluster status；核对节点列表与 planned 节点一致；观察集群分区事件', "standard": '所有节点 running；无 stopped/partitioned 节点；集群自动 healed 无频繁分区', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 54, "middleware": 'EMQX', "dimension": '容量', "name": '连接数使用率',
        "method": 'emqx ctl broker stats 或 Dashboard 查看 connections、live_connections；核对 max_connections 配置', "standard": '连接数 < max_connections 的 70%；无连接突增/突降；单节点连接负载均衡', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 55, "middleware": 'EMQX', "dimension": '容量', "name": '会话与订阅数量',
        "method": 'emqx ctl broker stats 查看 sessions、subscriptions、retained；Dashboard 观察趋势', "standard": '会话数、订阅数增长与业务量匹配；无会话泄漏（clean_start=false 的离线会话堆积）；retained 消息数量可控', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 56, "middleware": 'EMQX', "dimension": '性能', "name": '消息吞吐与丢弃',
        "method": 'emqx ctl broker stats 查看 messages.sent/received、messages.dropped、messages.rate；Dashboard 观察 TPS 曲线', "standard": 'dropped 增量为 0 或极小；吞吐稳定无毛刺；消息处理延迟 < 100ms；队列长度不持续增长', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 57, "middleware": 'EMQX', "dimension": '性能', "name": 'Erlang VM 内存与进程',
        "method": 'emqx ctl vm；emqx ctl broker stats；观察 memory.total、process count、run queue', "standard": '内存使用 < 70%（含 Erlang 与系统）；进程数稳定无持续增长；run queue 不堆积；GC 无长停顿', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 58, "middleware": 'EMQX', "dimension": '性能', "name": 'CPU、网络与文件句柄',
        "method": 'top、sar -n DEV 1、lsof -p <pid> | wc -l、cat /proc/<pid>/limits', "standard": 'CPU < 70%；带宽 < 60%；句柄使用率 < 70%（ulimit 已调至 100 万级）', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 59, "middleware": 'EMQX', "dimension": '可靠性', "name": '认证与 ACL',
        "method": '核对认证链（HTTP/MySQL/JWT）、ACL 规则、allow_anonymous 配置；统计认证失败次数', "standard": '匿名连接禁用；认证失败率 < 1%；ACL 按设备粒度授权；认证后端响应 < 100ms', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 60, "middleware": 'EMQX', "dimension": '可用性', "name": '监听端口与 TLS 证书',
        "method": 'emqx ctl listeners（核对 1883/8883/8083/8084/18083）；openssl s_client -connect <ip>:8883 查看证书有效期', "standard": '监听全部 running；证书剩余有效期 > 30 天；TLS 版本 ≥ 1.2，禁用弱加密套件；18083 不对公网开放', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 61, "middleware": 'EMQX', "dimension": '可靠性', "name": '桥接、规则引擎与数据集成',
        "method": 'emqx ctl bridges list / rules list（5.x：emqx ctl rules list）；Dashboard 查看连接器状态与规则命中数', "standard": '所有 bridge/connector running；规则命中与失败比例正常；无 SQL 规则阻塞消息流', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 62, "middleware": 'EMQX', "dimension": '容量', "name": '磁盘与数据目录',
        "method": 'df -h 数据盘；du -sh /var/lib/emqx /var/log/emqx；观察 mnesia 与 retained 占用', "standard": '磁盘使用 < 80%；数据目录增长平稳；日志按大小/天轮转保留 ≥ 7 天', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 63, "middleware": 'EMQX', "dimension": '日志', "name": '日志异常与告警',
        "method": 'grep -Ei "error|crash|failed|oom" emqx.log；查看 erlang.log、crash.dump；核对告警规则（告警 Webhook）', "standard": '无持续 ERROR；无 crash.dump；告警规则覆盖连接数、丢弃、节点掉线；告警可送达', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 64, "middleware": 'EMQX', "dimension": '安全', "name": 'License 与配额',
        "method": 'Dashboard「License」页核对到期时间、连接数/消息配额；emqx ctl license 查询', "standard": 'License 未过期（剩余 > 30 天）；实际用量 < 授权配额 80%', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 65, "middleware": 'EMQX', "dimension": '配置', "name": '版本与配置一致性',
        "method": '逐节点比对 emqx.conf、cluster.hocon；核对节点名、cookie、cluster.discovery、max_connections、listener 配置', "standard": '各节点配置一致（除节点名）；cookie 一致；版本统一；变更留痕', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 66, "middleware": 'MQ(RabbitMQ)', "dimension": '可用性', "name": '节点健康与告警状态',
        "method": 'rabbitmq-diagnostics -q ping；rabbitmqctl status；rabbitmq-diagnostics alarms；rabbitmqctl cluster_status', "standard": 'ping 返回 pong；节点 running；alarms 为空（无 memory/disk 告警）；集群节点全部 running', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 67, "middleware": 'MQ(RabbitMQ)', "dimension": '可靠性', "name": '队列深度与积压',
        "method": 'rabbitmqctl list_queues name messages messages_ready messages_unacknowledged consumers；Dashboard 观察 ready 曲线', "standard": '核心队列 messages_ready 稳定（< 1 万或按业务阈值）；无持续增长趋势；无长期无消费者的队列', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 68, "middleware": 'MQ(RabbitMQ)', "dimension": '可靠性', "name": '未确认消息（unacked）',
        "method": 'rabbitmqctl list_queues name messages_unacknowledged；对比 consumer 数量与 ack 速率', "standard": 'unacked 稳定且远小于 prefetch 上限；无 unacked 持续增长不回落', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 69, "middleware": 'MQ(RabbitMQ)', "dimension": '性能', "name": '消费速率与消费者数量',
        "method": 'rabbitmqctl list_queues messages_ready message_stats.publish_details.rate message_stats.deliver_get_details.rate；Dashboard', "standard": '消费速率 ≥ 生产速率；消费者数 ≥ 队列分区需求；单消费者无过载', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 70, "middleware": 'MQ(RabbitMQ)', "dimension": '性能', "name": '连接与通道数',
        "method": 'rabbitmqctl list_connections name user channels；rabbitmqctl list_channels；观察连接数趋势', "standard": '连接数稳定在连接池规模内；无连接/通道泄漏（持续单向增长）；单连接通道数合理', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 71, "middleware": 'MQ(RabbitMQ)', "dimension": '容量', "name": '内存与磁盘水位',
        "method": 'rabbitmqctl status 查看 memory、disk_free；核对 vm_memory_high_watermark、disk_free_limit', "standard": '内存使用 < 水位 80%（默认 40% 触发告警）；磁盘剩余 > disk_free_limit（建议 ≥ 内存大小）；无 memory/disk alarm', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 72, "middleware": 'MQ(RabbitMQ)', "dimension": '可靠性', "name": '镜像/仲裁队列同步',
        "method": 'rabbitmqctl list_queues name slave_pids synchronised_slave_pids（经典镜像）；quorum 队列查看 online/leader', "standard": '镜像队列 synchronised_slave_pids 为空表示同步完成；quorum 队列有 leader 且多数派在线；无 unsynchronised 长期存在', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 73, "middleware": 'MQ(RabbitMQ)', "dimension": '可靠性', "name": '集群分区与节点一致性',
        "method": "rabbitmqctl cluster_status 查看 partitions；核对各节点 running_nodes 互相包含；rabbitmqctl eval 'rabbit_nodes:cluster_nodes(...)'", "standard": 'partitions 为空；各节点 running_nodes 一致；无孤立节点', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 74, "middleware": 'MQ(RabbitMQ)', "dimension": '可靠性', "name": '交换机、绑定与不可路由消息',
        "method": 'rabbitmqctl list_exchanges name type；rabbitmqctl list_bindings；监控 unroutable/dropped 指标', "standard": '关键交换机存在且类型正确；绑定关系与业务一致；无大量不可路由消息被丢弃', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 76, "middleware": 'MQ(RabbitMQ)', "dimension": '资源', "name": 'Erlang 调度器、GC 与文件句柄',
        "method": 'rabbitmqctl status 查看 run_queue、processes、used_fd；rabbitmq-diagnostics runtime_thread_stats；观察 CPU', "standard": 'run_queue 不持续 > 0；进程数稳定；句柄使用 < 70%；CPU < 70%；GC 无长停顿', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 77, "middleware": 'MQ(RabbitMQ)', "dimension": '日志', "name": '日志与崩溃记录',
        "method": '查看 /var/log/rabbitmq/*.log，grep -Ei "error|crash|closed|exception"；检查 crash.log、erl_crash.dump', "standard": '无持续 ERROR；无 crash.log 新增；无 erl_crash.dump；日志按天轮转', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 78, "middleware": 'MQ(RabbitMQ)', "dimension": '安全', "name": '账号权限与暴露面',
        "method": 'rabbitmqctl list_users；rabbitmqctl list_permissions -p <vhost>；核对 guest 远程访问、5672/15672 暴露范围', "standard": 'guest 仅限 localhost；业务账号按 vhost 最小权限；管理端口不对公网开放；密码定期轮换', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 79, "middleware": 'MQ(RabbitMQ)', "dimension": '配置', "name": '版本与关键参数一致性',
        "method": 'rabbitmqctl version；比对各节点 rabbitmq.conf / advanced.config（cluster、heartbeat、prefetch 由客户端控制）', "standard": '版本统一（集群内一致）；关键参数一致；策略（HA policy）配置存在且生效；变更留痕', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 80, "middleware": 'Nginx', "dimension": '可用性', "name": '进程与监听端口',
        "method": 'ps -ef | grep nginx；ss -lntp | grep nginx；systemctl status nginx', "standard": 'master + worker 进程存在且 worker 数=配置值；80/443 等监听正常；无频繁重启（进程启动时间稳定）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 81, "middleware": 'Nginx', "dimension": '配置', "name": '配置语法与生效状态',
        "method": 'nginx -t；nginx -T 导出完整配置核对；reload 后 ps 查看 worker 是否更新', "standard": 'nginx -t 输出 syntax is ok / test is successful；reload 后无 worker 残留；配置与发布版本一致', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 82, "middleware": 'Nginx', "dimension": '性能', "name": '连接数与 QPS',
        "method": 'stub_status（Active/reading/writing/waiting）；access.log 统计 QPS：awk 按秒聚合；nginx -V 核对 worker_connections', "standard": 'Active 连接 < worker_processes×worker_connections 的 70%；waiting 占多数（keepalive 正常）；QPS 波动在基线 ±30%', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 83, "middleware": 'Nginx', "dimension": '性能', "name": '错误率（4xx/5xx）',
        "method": "统计 access.log 状态码分布：awk '{print $9}' access.log | sort | uniq -c；按业务路径分组", "standard": '5xx < 0.5%，4xx < 5%（按业务定）；无突发 5xx 峰值；499 比例可控', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 84, "middleware": 'Nginx', "dimension": '可靠性', "name": 'Upstream 健康与失败重试',
        "method": '核对 upstream 配置（max_fails、fail_timeout、backup、least_conn）；统计 upstream_status 与 upstream_connect_time', "standard": '所有后端节点可用且权重合理；max_fails/fail_timeout 配置合理（如 3/30s）；无节点长期被摘除', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 85, "middleware": 'Nginx', "dimension": '性能', "name": '后端响应时间',
        "method": 'access.log $upstream_response_time、$request_time；按 P95/P99 统计', "standard": 'P95 < 200ms、P99 < 500ms（按业务定）；request_time 与 upstream_response_time 差值小（Nginx 自身开销低）', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 86, "middleware": 'Nginx', "dimension": '安全', "name": 'TLS 证书有效期与协议',
        "method": 'openssl s_client -connect <ip>:443 -servername <domain> | openssl x509 -noout -dates；核对 ssl_protocols、ssl_ciphers；可用脚本批量扫描域名', "standard": '证书剩余有效期 > 30 天；仅启用 TLS 1.2/1.3；无弱加密套件；HSTS 按需开启', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 87, "middleware": 'Nginx', "dimension": '日志', "name": '错误日志与日志轮转',
        "method": 'grep -Ei "emerg|alert|crit|error" error.log；检查 logrotate 配置与切割结果；du -sh 日志目录', "standard": '无 emerg/alert/crit；error 级别无持续堆积；日志按天切割、保留 ≥ 7 天；日志目录占用 < 磁盘 20%', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 88, "middleware": 'Nginx', "dimension": '资源', "name": 'CPU、内存与文件句柄',
        "method": 'top -p <nginx pid>；free -m；cat /proc/<pid>/limits；ss -s', "standard": 'CPU < 70%；内存稳定无持续增长；句柄使用 < 70%；TIME_WAIT 数量可控', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 89, "middleware": 'Nginx', "dimension": '容量', "name": '限流、防刷与缓存',
        "method": '核对 limit_req/limit_conn 配置与触发日志；proxy_cache 命中率（$upstream_cache_status）', "standard": '限流阈值与业务匹配，触发次数可解释；缓存命中率 > 80%（启用缓存的场景）；缓存目录空间可控', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 90, "middleware": 'Nginx', "dimension": '安全', "name": '安全基线配置',
        "method": '核对 server_tokens off、autoindex off、请求方法限制、目录穿越防护、上传大小限制、隐藏文件访问', "standard": '版本信息不暴露；目录列表关闭；限制非法方法与路径；敏感文件（.git、.env）不可访问', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 91, "middleware": 'Nginx', "dimension": '配置', "name": '版本与漏洞',
        "method": 'nginx -v 核对版本；比对官方安全公告（CVE）；核对编译模块与第三方模块来源', "standard": '版本不低于官方稳定分支，无未修复高危 CVE；第三方模块来源可信；升级有测试与回滚方案', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 92, "middleware": 'Traefik', "dimension": '可用性', "name": '服务存活与版本',
        "method": 'systemctl status traefik / docker ps；traefik version；curl -s http://<ip>:8080/api/overview', "standard": '进程/容器 running 且重启次数稳定；版本与规划一致；API 返回正常 JSON', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 93, "middleware": 'Traefik', "dimension": '可靠性', "name": '路由与服务状态',
        "method": 'curl /api/http/routers；curl /api/http/services；Dashboard 查看 router 状态与 errors', "standard": '所有 router 状态 enabled；service 下 servers 均 healthy；无 router 报错（如 “field not found”）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 94, "middleware": 'Traefik', "dimension": '可靠性', "name": '后端健康检查与负载均衡',
        "method": '核对 service 的 healthCheck 配置（path/interval/timeout）；/api/http/services 查看 server 状态；统计 server 被摘除次数', "standard": '所有后端 server UP；健康检查间隔与超时合理；无单 server 承载全部流量（负载均衡生效）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 95, "middleware": 'Traefik', "dimension": '安全', "name": '证书与 ACME 续期',
        "method": '核对 certificatesResolvers（ACME/HTTP-01/DNS-01）；openssl s_client 查证书到期；acme.json 权限 600', "standard": '证书剩余有效期 > 30 天；ACME 自动续期成功日志；acme.json 权限 600；无证书过期告警', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 96, "middleware": 'Traefik', "dimension": '安全', "name": 'EntryPoints 与 TLS 配置',
        "method": '核对 entryPoints（web 80 / websecure 443）、TLS 版本与 cipher、HTTP→HTTPS 跳转；/api/entrypoints', "standard": '仅必要端口对外；TLS ≥ 1.2；强制 HTTPS 跳转；管理端口（8080/dashboard）仅内网或关闭', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 97, "middleware": 'Traefik', "dimension": '性能', "name": '请求错误率与延迟',
        "method": 'access log（JSON 格式）统计 DownstreamStatus、Duration；Prometheus 指标 traefik_http_requests_total / service_request_duration_seconds', "standard": '5xx < 0.5%；P95 延迟 < 200ms；无大量 502/504', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 98, "middleware": 'Traefik', "dimension": '可靠性', "name": 'Provider 同步状态',
        "method": '核对 providers（Docker/Kubernetes/File/Consul）配置；日志观察 provider 刷新与错误；/api/overview 查看 providers', "standard": '所有 provider 状态正常；服务发现延迟 < 30s；无 “provider error” 日志；File provider 配置热加载生效', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 99, "middleware": 'Traefik', "dimension": '配置', "name": '动态配置与中间件生效',
        "method": '核对 middlewares（basicAuth、forwardAuth、rateLimit、headers、redirect）；curl -I 验证 header 与跳转', "standard": '认证中间件对敏感路由生效；限流阈值合理；安全 Header（HSTS、X-Frame-Options）已下发；重定向正确', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 100, "middleware": 'Traefik', "dimension": '日志', "name": '日志级别与访问日志',
        "method": '核对 log.level（建议 INFO）、accessLog 是否开启与格式；grep -Ei "error|panic" traefik.log', "standard": '无 panic/fatal；ERROR 可控且有记录；access log 保留 ≥ 7 天；敏感信息（Authorization）脱敏', "freq": '每7天（可配置）', "risk": '低',
        "auto": True,
    },
    {
        "no": 101, "middleware": 'Traefik', "dimension": '资源', "name": 'CPU、内存与文件句柄',
        "method": 'top / docker stats；lsof -p <pid> | wc -l；核对容器 limits', "standard": 'CPU < 60%；内存稳定（GC 正常）；句柄使用 < 70%；无 OOMKilled 记录', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 103, "middleware": 'Flink', "dimension": '可用性', "name": 'JobManager / TaskManager 存活',
        "method": 'curl http://<jm>:8081/overview；/taskmanagers 查看注册数；核对 HA 配置与 leader', "standard": 'JM 与 TM 全部存活且注册数与规划一致；HA 下 leader 唯一；无 TM 掉线', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 104, "middleware": 'Flink', "dimension": '可靠性', "name": '作业状态与失败重启',
        "method": 'curl /jobs/overview 查看 state、start-time、last-modification；/jobs/:id/exceptions 查看异常；统计 fullRestarts', "standard": '所有作业 RUNNING；无 FAILED/RESTARTING 长期停留；重启次数日增 < 3（按业务定）', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 105, "middleware": 'Flink', "dimension": '可靠性', "name": 'Checkpoint 成功率与耗时',
        "method": 'curl /jobs/:id/checkpoints 查看 counts、latest completed/failed；核对 checkpointInterval、timeout、state backend', "standard": '失败次数增量为 0；单次耗时 < interval 的 50%；checkpoint 大小稳定无暴涨；无 checkpoint 过期', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 107, "middleware": 'Flink', "dimension": '性能', "name": '反压（Backpressure）',
        "method": 'curl /jobs/:id/vertices/:vid/backpressure；Web UI 查看各算子 busy/backpressured 比例；metrics flink_taskmanager_job_task_backPressuredTimeMsPerSecond', "standard": '反压比例 < 30%；无持续 100% 反压；上下游 busy 分布均衡', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 108, "middleware": 'Flink', "dimension": '容量', "name": 'Slot 使用率与并行度',
        "method": 'curl /taskmanagers 查看 slotsNumber/freeSlots；Web UI 查看 slot 分配；核对作业并行度', "standard": 'slot 使用率 < 90%；无 slot 碎片导致资源浪费；并行度与数据量匹配', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 109, "middleware": 'Flink', "dimension": '性能', "name": 'TaskManager 内存与 GC',
        "method": '核对 taskmanager.memory 配置（framework/heap/managed/network）；jstat -gcutil；metrics GC 时间', "standard": '堆使用 < 75%；GC 时间占比 < 5%（老年代无持续增长）；无频繁 OOM 与容器被 kill', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 110, "middleware": 'Flink', "dimension": '可靠性', "name": 'Kafka Source Lag 与 Watermark',
        "method": 'metrics flink_taskmanager_job_task_operator_KafkaSourceReader_currentFetchEventTimeLag、records-lag-max；Web UI watermark 延迟', "standard": '消费 Lag < 10 万或可控；watermark 延迟 < 业务允许窗口（如 1 分钟）；无 watermark 停滞', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 111, "middleware": 'Flink', "dimension": '性能', "name": '算子吞吐与处理延迟',
        "method": 'Web UI 各算子 numRecordsIn/Out per second；metrics 处理延迟；对比历史基线', "standard": '吞吐稳定在基线 ±20%；无数据倾斜（单 subtask 承载显著高于均值）；处理延迟满足 SLA', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 112, "middleware": 'Flink', "dimension": '容量', "name": '状态大小与本地磁盘',
        "method": '/jobs/:id/checkpoints 查看 state size；RocksDB 场景核对 local dir 与磁盘余量；metrics state size', "standard": '状态大小增长与业务匹配（无无限增长）；本地磁盘 < 80%；无 state 清理失败', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 113, "middleware": 'Flink', "dimension": '日志', "name": '日志异常',
        "method": '查看 jobmanager.log、taskmanager.log，grep -Ei "error|exception|outofmemory|timeout"；聚合到 ELK 检索', "standard": '无 OOM、checkpoint 超时、task 失败、连接拒绝的持续报错；日志按大小轮转保留 ≥ 7 天', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 114, "middleware": 'Flink', "dimension": '资源', "name": 'CPU、网络与集群资源',
        "method": '核对 YARN/K8s 资源队列与容器 limits；top / cAdvisor；网络吞吐 metrics', "standard": 'CPU < 75%；无容器被限流（throttling）；网络带宽 < 60%；资源队列无排队', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 115, "middleware": 'Flink', "dimension": '配置', "name": '高可用与版本一致性',
        "method": '核对 HA（ZK/K8s HA）、checkpoint 存储、restart-strategy；比对各节点 flink-conf.yaml 与版本', "standard": 'HA 生效且 leader 可切换；各节点配置一致；版本统一；升级有 savepoint 与回滚方案', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 116, "middleware": '通用', "dimension": '可用性', "name": '主机与端口连通性',
        "method": 'ping <ip> -c 4；telnet <ip> <port> 或 nc -zv <ip> <port>；跨网段 traceroute', "standard": '丢包率 0；延迟 < 1ms（同机房）；业务端口可连通；无安全组/防火墙拦截', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 117, "middleware": '通用', "dimension": '可用性', "name": '进程与自启/容器重启',
        "method": 'systemctl status <svc>；ps -ef | grep <svc>；容器核对 docker ps -a 与 restart 次数、K8s restartCount', "standard": '进程存活且启动时间稳定；systemd enabled；容器 restart 次数无持续增长；无 OOMKilled', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 118, "middleware": '通用', "dimension": '资源', "name": 'CPU、内存与负载',
        "method": 'top / vmstat 1 5 / sar -u；free -m；负载 uptime；容器 docker stats', "standard": 'CPU < 70%；内存使用 < 80% 且无 swap 抖动；load average < 核数；无持续单核 100%', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 119, "middleware": '通用', "dimension": '容量', "name": '磁盘空间与 inode',
        "method": 'df -h；df -i；du -sh 各数据/日志目录；lsof +L1 查已删除未释放文件', "standard": '磁盘使用 < 80%；inode 使用 < 70%；无已删除但句柄未释放的大文件', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 120, "middleware": '通用', "dimension": '可靠性', "name": '时间同步',
        "method": 'chronyc tracking / ntpq -p；timedatectl；比对节点间时间差', "standard": '与 NTP 源偏差 < 1s（集群要求 < 500ms）；同步源可达；时区统一为 Asia/Shanghai', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 121, "middleware": '通用', "dimension": '性能', "name": '运行时的 GC 与线程（JVM 类）',
        "method": 'jstat -gcutil <pid> 1000 10；jstack <pid> 抽样；核对 -Xms/-Xmx、元空间、GC 日志', "standard": '堆使用 < 70%；Full GC < 1 次/小时；无阻塞线程堆积；GC 日志开启且保留', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 122, "middleware": '通用', "dimension": '日志', "name": '日志轮转与保留',
        "method": '核对 logrotate / 应用日志框架策略；du -sh 日志目录；抽查最近切割文件', "standard": '按天或按大小轮转；保留 ≥ 7 天（按合规要求）；日志目录占用 < 磁盘 20%；无单个超大文件', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
    {
        "no": 123, "middleware": '通用', "dimension": '可靠性', "name": '配置与数据备份',
        "method": '核对备份任务与备份文件（配置、数据、证书）；抽样在测试环境恢复；记录最近成功时间', "standard": '关键中间件配置每日备份、数据按 RPO 备份；最近一次成功 < 24h；恢复演练每季度 ≥ 1 次', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 125, "middleware": '通用', "dimension": '安全', "name": '安全基线与暴露面',
        "method": '核对默认口令、弱口令、匿名访问、管理端口暴露（nmap 扫描）；账号权限与最小化原则', "standard": '无默认/弱口令；管理端口仅内网；关闭匿名访问；账号按角色最小权限；高危端口不对公网开放', "freq": '每7天（可配置）', "risk": '高',
        "auto": True,
    },
    {
        "no": 127, "middleware": '通用', "dimension": '安全', "name": '证书与凭据统一管理',
        "method": '建立证书台账（域名、到期日、签发机构、部署位置）；扫描所有 TLS 端口有效期；核对密钥权限', "standard": '所有证书剩余有效期 > 30 天且有到期告警；私钥权限 600 且不入库；凭据集中管理并定期轮换', "freq": '每7天（可配置）', "risk": '中',
        "auto": True,
    },
]


def get_checklist():
    """返回清单与覆盖率统计。"""
    total = len(CHECKLIST)
    auto = sum(1 for i in CHECKLIST if i.get("auto"))
    by_mw = {}
    for i in CHECKLIST:
        row = by_mw.setdefault(i["middleware"], {"total": 0, "auto": 0})
        row["total"] += 1
        if i.get("auto"):
            row["auto"] += 1
    return {"total": total, "auto": auto, "manual": total - auto,
            "by_middleware": by_mw, "items": CHECKLIST}
