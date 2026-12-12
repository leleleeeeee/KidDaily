# KidDaily 每日小练习

部署在 NAS 上的儿童每日练习站：每天自动生成数学题和数独题，浏览器访问，自动判分，全部做对才能打卡。

面向 6 岁小朋友设计，界面支持触屏，兼容老款 iPad（一代 iPad Air / iOS 12 Safari）。

## 功能

- **每日任务**：每天 10 道 20 以内加减法 + 2 盘 4×4 数独，按日期固定，刷新不变。
- **自动生成**：服务端内置生成器，数学题答案由算式直接计算，数独题保证唯一解。
- **提交判分**：做完点「提交检查」，后端判分，标出错误题目并清空答案重做。
- **全对打卡**：所有题目最终全部做对才打卡，记录星星和连续天数。
- **日历**：查看本月打卡记录、连续天数、累计星星。
- **家长设置**：调整数学/数独难度、重新生成今日题目（需家长密码）。
- **自动备份**：每天首次访问时备份数据库到 `data/backups/`，保留 30 天。

## 技术栈

- 后端：Python 3.14 标准库（`http.server` + `sqlite3`），零第三方依赖。
- 前端：原生 HTML / CSS / JavaScript，无框架、无 CDN、无外部字体。
- 部署：单个 Docker 容器。

## 本地运行

```bash
cd backend
python -m app.main
```

打开 <http://127.0.0.1:8080>。

默认数据目录为项目根的 `data/`，首次运行自动创建 SQLite 数据库。

## 测试

```bash
cd backend
python -m unittest discover -s tests -v
```

## Docker 部署（绿联 NAS）

1. 把整个项目目录复制到 NAS 的共享目录（例如 `docker/kiddaily`）。
2. 在 UGOS 的 Docker / 容器管理里导入 `docker-compose.yml`，或 SSH 登录后执行：

   ```bash
   docker compose up -d --build
   ```

3. 浏览器访问 `http://<NAS-IP>:8080`。
4. 数据保存在项目目录的 `data/` 下（compose 已挂载到容器 `/data`），升级容器不会丢失。

### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `PORT` | `8080` | 服务端口 |
| `HOST` | `0.0.0.0` | 监听地址 |
| `DATA_DIR` | `<项目根>/data` | 数据目录（数据库与备份） |
| `FRONTEND_DIR` | `<项目根>/frontend` | 前端静态文件目录 |
| `PARENT_PIN` | `1234` | 家长设置密码 |
| `TZ` | 系统时区 | 建议容器内设为 `Asia/Shanghai` |

## 目录结构

```
KidDaily/
├─ backend/
│  ├─ app/
│  │  ├─ config.py        # 环境变量与路径配置
│  │  ├─ db.py            # SQLite 表结构与连接
│  │  ├─ service.py       # 每日任务、判分、打卡、备份
│  │  ├─ server.py        # HTTP 路由与静态文件
│  │  ├─ main.py          # 启动入口
│  │  └─ generators/
│  │     ├─ math_gen.py   # 20 以内加减法生成器
│  │     └─ sudoku.py     # 4×4 数独生成/求解/唯一解校验
│  └─ tests/              # unittest 测试
├─ frontend/
│  ├─ index.html
│  ├─ app.js
│  └─ style.css
├─ Dockerfile
├─ docker-compose.yml
└─ README.md
```

## 设计说明

- **正确性**：数学题答案由生成时的算式计算得出，并用独立测试复核；数独题挖洞时用解数计数器保证唯一解，判分时与唯一解比对。
- **iPad 适配**：自定义大号数字键盘（不弹系统键盘）、大触控区域、竖屏/横屏布局，避免旧 Safari 不支持的新语法与新 CSS。
- **判分流程**：前端只做即时提示，最终判定由后端完成并入库；已做对的题会被锁定，不会因为重做而失效。
