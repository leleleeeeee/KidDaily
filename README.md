# KidDaily 每日小练习

部署在 NAS 上的儿童每日练习站：每天按家长编排（周末）或周中学习主题自动生成一页或多页练习（数学、数独、语文、拼音、英语），浏览器访问，自动判分，全部页面完成后才能打卡。

面向 6 岁小朋友设计，界面支持触屏，兼容老款 iPad（一代 iPad Air / iOS 12 Safari）。

## 功能

- **每日任务（按星期自动安排）**：
  - 周末：2 页数学 + 2 页数独 + 1 页语文练习（识字或古诗抄写），共 5 页，全部通过后打卡。
  - 周中：每周一个学习主题（拼音声母 / 拼音韵母 / 英语字母 / 英语音标 / 识字），内容平均分到 5 天，一周刚好学完；当天学习完成即打卡。
- **分页审阅**：每页独立提交，本页全部做对才能进入下一页。
- **自动生成**：服务端内置生成器，数学题答案由算式直接计算，数独题保证唯一解，识字题来自内置字表。
- **提交判分**：做完点「提交检查」，后端判分，标出错误题目并清空答案重做。
- **全对打卡**：所有页面最终全部做对才打卡，记录星星和连续天数。
- **语文练习**：识字（487 个生活常用字，每字带 2-3 个组词、笔顺动画和普通话/粤语朗读；周中每页 4 个、周末每页 8 个）或古诗抄写（内置 50 首经典古诗，田字格排版，点字可放大循环演示笔顺）。可在家长设置中指定或随机，写完自己确认。
- **拼音 / 英语**：拼音（声母、韵母、声调、拼读、跟读、书写）、英语（大小写配对、字母顺序、听音选字母、看图选词、单词缺字母、跟读、书写），每页只练一种题型，数量按约 2–3 分钟一页配置。可加入周中/周末编排，也可在自由练习里单独选择。
- **日历**：查看本月打卡记录、连续天数、累计星星。
- **错题复习**：自由练习里可选「复习错题」，按最近做错且尚未做对的题出页练习（不影响打卡），做对后自动移出复习范围。
- **识字间隔抽字**：周末与练习的识字页按「最近没见过的字优先」抽字，避免刚学过的字反复出现、常用字长期不见面。
- **草稿续做**：未提交的答案自动保存到服务端，刷新页面或换设备后可继续做，不用从头来过。
- **家长周报**：家长页显示本周打卡天数、各科答对率、识字覆盖（本周见过与累计见过的字数；见过不等于掌握）。
- **家长设置**：周中学习主题（每周一个，5 天学完）、周末编排（每页可选题型、难度、数量，题量分短/中/长三档，支持随机；另有轻量/标准/挑战一键预设与预计总时长预览），数学按数值范围 4 级（10/20/50/100 以内）、数独 4×4/6×6/9×9、语文识字/古诗，重新生成今日题目（需家长密码）。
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

测试期间如果希望每次启动都是全新状态，可开启自动清空做题历史（保留难度设置）：

```bash
RESET_ON_START=1 python -m app.main
```

Windows PowerShell 下为 `$env:RESET_ON_START='1'; python -m app.main`。正式使用不要开启。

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

## 更新与缓存

代码更新后需要重建并重启容器（`./data` 数据卷不受影响）：

```bash
docker compose up -d --build
```

前端资源带自动版本号，`index.html` 不缓存，正常情况下 iPad 刷新即可看到新版本。若 iPad 上仍是旧页面（Safari 偶发强缓存），做一次以下任一操作：

- 打开一次 `http://<NAS-IP>:8080/?v=1`；
- 在 Safari 设置中清除该网站数据；
- 如果添加到了主屏幕，删除图标后重新添加。

家长页底部会显示当前前端版本号，可用来核对 iPad 与服务器是否一致。页面打开期间也会定时检查版本，发现新版本时顶部会提示「有新版本，点这里刷新」，不需要清理浏览器历史记录。若通过反向代理访问，请确认代理没有缓存静态资源（本应用的 HTML 已声明 `no-store`）。

## 目录结构

```
KidDaily/
├─ backend/
│  ├─ app/
│  │  ├─ config.py        # 环境变量与路径配置
│  │  ├─ db.py            # SQLite 表结构与连接
│  │  ├─ service.py       # 每日任务、判分、打卡、备份
│  │  ├─ server.py        # HTTP 路由与静态文件；周中主题编排见 curriculum.py
│  │  ├─ main.py          # 启动入口；题型元数据单一来源见 kinds.py
│  │  └─ generators/
│  │     ├─ math_gen.py   # 加减法生成器（按数值范围分级）
│  │     ├─ sudoku.py     # 4×4/6×6/9×9 数独生成/求解/唯一解校验
│  │     ├─ literacy.py   # 识字题与 487 字字表
│  │     └─ poem.py       # 拼音六种题型；英语九种题型；古诗抄写内容
│  └─ tests/              # unittest 测试
├─ frontend/
│  ├─ index.html
│  ├─ app.js
│  ├─ style.css
│  └─ hanzi-data.js      # 生成的笔顺数据（841 字，约 1.5 MB，按需懒加载）
├─ scripts/
│  └─ build_hanzi_data.py # 从 hanzi-writer-data 重新生成笔顺数据
├─ licenses/
│  └─ ARPHICPL.TXT       # 笔顺数据所用字体的许可证
├─ Dockerfile
├─ docker-compose.yml
└─ README.md
```

## NAS 部署（最简单的方式）

前提：GHCR 上已有 `ghcr.io/leleleeeeee/kiddaily:latest` 镜像（推送代码后由 GitHub Actions 自动构建，见 `.github/workflows/docker.yml`）。

1. 在 NAS 上建一个目录，例如 `docker/KidDaily`，把 `docker-compose.nas.yml` 放进去。
2. 打开绿联 Docker 的「Compose / 项目」→ 新建项目 → 粘贴 yaml → 部署。
3. 浏览器打开 `http://<NAS-IP>:8080` 即可使用。

更新版本：

- **自动**：watchtower 每小时检查一次 GHCR，有新镜像就自动重建 `kiddaily`。想立即检查，重启一下 `kiddaily-watchtower` 容器即可。
- **手动**：在绿联 Docker 里对 `kiddaily` 项目点「拉取镜像」，再「重建 / 重新部署」容器；或直接重新部署本 yaml（`pull_policy: always` 会自动拉最新镜像）。
- 更新后 iPad 刷新页面。

说明：

- 更新只替换镜像，`data/` 卷里的打卡记录和家长设置不会被覆盖；请保持 yaml 里的 `./data:/data` 路径不变。
- `PARENT_PIN` 是 yaml 里的环境变量：若重新粘贴仓库里的默认 yaml，密码会回到 1234，记得改回你自己的。
- 打卡数据在 NAS 目录的 `data/` 里，更新不丢。
- watchtower 的 `DOCKER_API_VERSION=1.40` 是为兼容绿联 NAS 的 Docker；如果日志仍报 API 版本错误，删除 watchtower 服务、改用手动更新即可。
- GitHub 仓库和 GHCR 镜像**都设为公开**时，NAS 无需登录即可拉取；私有镜像则需要先在 NAS 上执行 `docker login ghcr.io`。
- 家长密码通过 yaml 里的 `PARENT_PIN` 修改（默认 1234）。

## 第三方数据

笔顺数据来自 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi)，经 [hanzi-writer-data](https://github.com/chanind/hanzi-writer-data) 打包；字形源自 Arphic 字体，使用 Arphic Public License。许可证全文见 `licenses/ARPHICPL.TXT`。字表扩充后可用 `scripts/build_hanzi_data.py` 重新生成。

## 发音说明（iPad 兼容）

- 朗读使用设备自带的语音合成（Web Speech API），应用本身不联网，也不自带音频文件。
- 「普」按钮在检测到普通话语音时显示，「粤」按钮在检测到粤语（`yue` / `zh-HK`）语音时显示；没有对应语音时按钮隐藏，页面底部会提示。
- iPad Air 1（iOS 12 Safari）支持该接口，但具体可用语言取决于系统安装的语音包，无法保证每台设备都有粤语语音。如需保证粤语发音，可改为内置音频文件（需要额外的音频资源）。

## 设计说明

- **正确性**：数学题答案由生成时的算式计算得出，并用独立测试复核；数独题挖洞时用解数计数器保证唯一解，判分时与唯一解比对。
- **iPad 适配**：自定义大号数字键盘（不弹系统键盘）、大触控区域、竖屏/横屏布局，避免旧 Safari 不支持的新语法与新 CSS。
- **判分流程**：前端只做即时提示，最终判定由后端完成并入库；已做对的题会被锁定，不会因为重做而失效。
