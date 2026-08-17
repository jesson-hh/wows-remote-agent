# 部署与排错

## 推荐网络结构

```text
控制电脑上的 Codex
        │
        │ MCP + Bearer Token
        │ Tailscale 加密网络
        ▼
游戏电脑 :8765
        ├─ /mcp
        ├─ /health
        └─ /v1/*
```

不要在路由器上做端口转发，也不要把 8765 直接暴露到公网。Windows 防火墙规则只允许 Tailscale 使用的 `100.64.0.0/10` 地址段访问此端口。

## 为什么不用 Windows 服务

现代 Windows 把服务放入 Session 0，而用户桌面运行在另一个交互会话。服务即使成功启动，也常常只能得到黑屏或无法向游戏发送输入。安装器因此为当前用户创建计划任务，并使用 `Interactive` 登录类型。

这意味着：

- 游戏电脑必须已经登录；
- 桌面不能处于锁屏状态；
- 切换用户后需要在目标用户会话中启动任务；
- 远程桌面断开有时会改变分辨率，建议使用本地显示器或 HDMI 虚拟显示器。

## Tailscale 检查

两台电脑分别运行：

```powershell
tailscale status
tailscale ip -4
```

从控制电脑测试：

```powershell
Test-NetConnection 100.x.y.z -Port 8765
Invoke-RestMethod http://100.x.y.z:8765/health
```

如果端口不通，确认：

1. 两台电脑在同一个 tailnet；
2. 游戏电脑任务正在运行；
3. Tailscale ACL 没有阻止控制电脑；
4. Windows 防火墙中存在 `WoWS Remote Agent (Tailscale only)`；
5. 配置文件中的端口与测试端口一致。

## 截图黑屏或坐标错误

- 把游戏切换为“无边框窗口”，不要使用独占全屏；
- 固定 Windows 缩放比例和游戏 UI 缩放；
- 不要在校准后改变主显示器；
- 确认计划任务运行在当前可见的用户会话；
- 远程桌面断开后重新运行校准。

## 游戏启动但无法聚焦

不同发行渠道的启动器和游戏进程名可能不同。打开任务管理器确认实际进程名，然后在本机编辑：

```text
C:\ProgramData\WoWSRemoteAgent\config.json
```

把进程名加入 `game.process_names`，把窗口标题的一部分加入 `game.window_title_contains`，随后重启任务：

```powershell
Stop-ScheduledTask -TaskName 'WoWS Remote Agent'
Start-ScheduledTask -TaskName 'WoWS Remote Agent'
```

## 轮换访问令牌

重新生成令牌后，需要同步更新控制电脑的用户环境变量并重启 Codex。最简单的方法是卸载时保留配置，然后手动修改 `auth.token`；令牌至少 32 字符，建议使用 48 个随机字节。

不要通过普通聊天发送令牌。
