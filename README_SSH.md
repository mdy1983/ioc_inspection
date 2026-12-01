# SSH远程监控配置说明

#打包命令
.\.venv\Scripts\pyinstaller.exe `
  --name ioc_inspection `
  --add-data "templates;templates" `
  --add-data "static;static" `
  --add-data "config.template.json;." `
  --hidden-import patrol_report_push `
  --hidden-import config_loader `
  --hidden-import ioc_logging `
  --collect-submodules apscheduler `
  --collect-all flask `
  --collect-all jinja2 `
  app.py

## 问题说明

之前的代码只监控本地机器，导致所有主机显示相同的数据。现在已经改为通过SSH远程监控每台主机的实际资源使用情况。

## 配置方法

### 1. 编辑 config.json

在 `config.json` 文件中配置SSH连接信息：

```json
{
  "thresholds": {
    "cpu": 80,
    "memory": 80,
    "disk": 85
  },
  "ssh": {
    "username": "root",
    "password": "",
    "key_file": "/path/to/your/private/key",
    "timeout": 5,
    "port": 22
  }
}
```

### 2. SSH认证方式

#### 方式一：SSH密钥认证（推荐）

1. 生成SSH密钥对（如果还没有）：
   ```bash
   ssh-keygen -t rsa -b 4096
   ```

2. 将公钥复制到远程主机：
   ```bash
   ssh-copy-id username@remote_host
   ```

3. 在 `config.json` 中配置私钥路径：
   ```json
   "key_file": "/home/user/.ssh/id_rsa"
   ```

#### 方式二：密码认证

如果需要使用密码认证，需要安装 `sshpass`：

**Linux:**
```bash
sudo apt-get install sshpass  # Debian/Ubuntu
sudo yum install sshpass      # CentOS/RHEL
```

**Windows:**
- 安装 Git Bash 或 WSL，然后安装 sshpass
- 或者使用 SSH 密钥认证（推荐）

然后在 `config.json` 中配置密码（不推荐，安全性较低）：
```json
"password": "<YOUR_PASSWORD>"
```

### 3. 测试SSH连接

在配置完成后，可以手动测试SSH连接：

```bash
ssh -i /path/to/key username@host_ip "echo 'test'"
```

如果连接成功，说明配置正确。

## 注意事项

1. **SSH密钥权限**：确保私钥文件权限正确（Linux/Mac）：
   ```bash
   chmod 600 /path/to/private/key
   ```

2. **防火墙**：确保SSH端口（默认22）未被防火墙阻止

3. **用户权限**：确保SSH用户有权限执行系统监控命令（top, free, df）

4. **并发连接**：系统会并发连接最多10台主机，如果主机数量很多，可能需要调整超时时间

5. **Windows主机**：当前实现主要针对Linux主机，Windows主机需要不同的命令，可以后续扩展

## 故障排查

如果某些主机显示为"异常"或数据为0：

1. 检查SSH连接是否正常
2. 查看Flask控制台的错误信息
3. 确认远程主机上是否有 `top`, `free`, `df` 命令
4. 检查SSH密钥或密码是否正确
5. 确认网络连接和防火墙设置

## 性能优化

- 系统使用线程池并发监控多台主机，最多10个并发连接
- 默认超时时间为5秒，可以在配置中调整
- 如果主机数量很多，建议分批监控或增加超时时间

