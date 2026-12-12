"""识字页：从常用字表中随机取字，用于认读与书写练习。

笔顺数据由 scripts/build_hanzi_data.py 从 hanzi-writer-data 生成，
前端在需要时加载 frontend/hanzi-data.js。
"""

PER_PAGE = 4

# 生活常用字（按主题分组，程序自动去重保序）
CHAR_BANK = list(dict.fromkeys("""
一 二 三 四 五 六 七 八 九 十 百 千 万 零 两
人 口 手 足 目 耳 鼻 头 牙 舌 心 身 体 脸 发
爸 妈 爷 奶 哥 姐 弟 妹 家 亲
我 你 他 她 它 们 大 家 朋 友 同 学 老 师
日 月 水 火 土 山 石 田 天 地 云 风 雨 雪 星 光 气 电 河 海 湖
牛 羊 马 鸟 鱼 虫 猫 狗 鸡 鸭 兔 猪 虎 龙 蛇 猴 鼠 象 鹅 狼 熊 鹿
花 草 树 木 禾 苗 竹 叶 果 瓜 豆 米
红 黄 蓝 绿 白 黑 紫 灰 粉
上 下 左 右 前 后 里 外 东 南 西 北 中 间 旁 边
早 晚 年 月 时 分 今 明 昨 春 夏 秋 冬
来 去 出 入 开 关 走 跑 跳 飞 坐 立 吃 喝 看 听 说 读 写 画 唱 笑 哭 睡 穿 拿 放 买 卖 有 是 无 不 在 给
多 少 长 短 高 低 新 旧 好 坏 快 慢 冷 热 干 湿 甜 苦 圆 方 尖 软 硬 轻 重 深 浅 远 近 满 空 亮 暗
学 校 书 笔 字 课 桌 椅 作 业
车 门 票 路 桥 房 子 窗 灯 衣 服 鞋 帽 碗 筷 勺 杯
饭 菜 肉 蛋 汤 面 糖 盐 茶 粥
床 被 枕 厨 屋 厅 伞 包 钟 表 球 玩 具 铅 橡 皮 裤 袜
洗 刷 扫 擦 抱 推 拉 提 举 拍 摸 闻 尝 数 认 答
沙 泥 冰 声 音 味 香 臭 晴 阴 爱 想 要 会 能 可 请 谢
""".split()))


def generate_items(rng, count=PER_PAGE):
    """生成一页识字内容，返回 [(prompt, answer), ...]。"""
    count = min(count, len(CHAR_BANK))
    pool = list(CHAR_BANK)
    rng.shuffle(pool)
    return [({"char": char}, {"value": char}) for char in pool[:count]]
