# XInput Recorder

[English](README.md)

面向学术与行为研究的**只读、高频 Xbox 手柄输入采集库**，附带实时 Web 仪表盘。

它在后台轮询 `XInputGetState()`（不注入输入、不抢焦点、不修改游戏），以默认 1000 Hz 记录玩家在**任意游戏**中的手柄操作，并附带微秒级时间戳。核心库**零强制第三方依赖**。

> 仅支持 Windows（`xinput1_4.dll`）与 XInput 兼容手柄；不采集键鼠，不做按键注入或宏。

![实时仪表盘：按键高亮、逐键波形、扳机条与实测延迟](docs/images/dashboard.png)

---

## 原理

XInput 是共享轮询 API：游戏每帧读取手柄，独立进程也能同时读到同一份状态。`XInputGetState()` 返回的是只读状态快照、无副作用——既不会消耗游戏的按键事件，也不会改变游戏读到的状态（已对照 MSDN 文档查证）。因此记录器是一个纯粹的测量仪器：游戏照常运行，录制同时进行。

## 安装

```bash
pip install .
# 开发 / 分析可选依赖
pip install -e ".[dev,analysis]"
```

## 用法

### Python API

```python
from xinput_recorder import ControllerRecorder, analyze_file

with ControllerRecorder(hz=1000, user_index=0, out="session.csv",
                        dashboard=True) as rec:   # 在这段代码期间正常玩游戏
    ...

session = rec.session
result = analyze_file("session.csv")
print(result["stats"])
print(result["events"][:3])
```

### 命令行

```bash
# 以 1000 Hz 录制并开启实时仪表盘
xinput-record --hz 1000 --out session.csv --user 0 --dashboard

# 局域网访问（手机 / 平板 / 副屏）
xinput-record --out session.csv --dashboard --host 0.0.0.0

# 无手柄演示
xinput-record --source fake --seconds 3 --dashboard

# 实测采样性能
xinput-selftest --seconds 2
```

使用 `--dashboard` 后在浏览器打开 `http://127.0.0.1:8765/`（局域网用本机 IP）。仪表盘显示按键高亮、双摇杆、扳机压力、每个按键的实时波形，以及实测端到端延迟。高亮保持全速跟手，波形限流到 30 fps 以保证流畅。

页面同样完全自适应，通过局域网在手机或平板上打开即可：

<img src="docs/images/dashboard-mobile.png" alt="窄屏下的仪表盘：手柄与实时信号上下堆叠" width="320">

### 常驻仪表盘

```bash
python run_dashboard.py --out dashboard_live.csv    # 运行直到 Ctrl-C
python run_dashboard.py --user 1                     # 使用 1 号槽位的手柄
python run_dashboard.py --no-record                  # 只看画面，不录 CSV
```

## CSV 字段

| 列 | 含义 |
|---|---|
| `timestamp_us` | 微秒级单调时钟时间戳 |
| `packet` | XInput 包号（状态变化时递增） |
| `buttons` | 16 位按键位掩码 |
| `lt` / `rt` | 左右扳机压力，0–255 |
| `ls_x,ls_y,rs_x,rs_y` | 双摇杆坐标，-32768…32767 |
| `connected` | 连接状态（1/0） |
| `held_us` | 状态持续时长（`change_only` 模式下有效） |

`--change-only` 只在状态变化时写一行而非每个采样都写——1 kHz 全量录制约 60–100 MB/小时，该模式可显著减小文件。

## 分析 API

- `events(session)` — 按键按下/抬起事件与按压时长
- `trigger_curves(session)` — 扳机力度曲线、峰值、上升时间
- `stick_trajectory(session, side)` — 摇杆轨迹、路径长度、抖动 RMS
- `stats(session)` — 实际采样率、间隔均值/最大值、抖动
- `analyze_file(path)` — 一次返回以上全部结果（dict）

## 精度说明

Windows 的 `time.sleep()` 精度约 1 ms。采集线程采用「先睡大部分间隔、末段自旋」的自适应策略以逼近 1 kHz；`xinput-selftest` 会**实测**达成率、平均/最大间隔与抖动并如实报告，而不是虚标一个保证值。开启仪表盘不会降低采集精度（推送循环与采集解耦）。

注意：Xbox 键（Guide）和截图键（Share/Capture）不由 `XInputGetState()` 返回，仪表盘上已标注为不支持。

## 测试

```bash
python -m pytest -q
```

所有测试注入假数据源：无需真实手柄，且可在任意平台运行。

## 许可证

[MIT](LICENSE) © 2026 wuuwuu26
