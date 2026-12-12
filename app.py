from flask import Flask, render_template, jsonify, request
import time
import random
import uuid

app = Flask(__name__)

STACKABLE_TOPPINGS = ["sausage", "beef"]
SINGLE_TOPPINGS = ["cheese", "meat"]
SHIRT_COLORS = ["#8fbf9f", "#e8a0a6", "#8fa8d0", "#ebc97a", "#d4a5e8", "#f5c890", "#f0a8b8", "#a8d8b8"]
HAIR_COLORS = ["#6b4a34", "#8c5a3b", "#3f332c", "#b7624b", "#4a3728", "#5c4033", "#8b4513"]
ACCESSORIES = ["hat", "glasses", "bow", "none", "none", "none"]

OVEN_LEVELS = [
    {"name": "老旧家用烤箱", "time": 12, "cost": 0, "capacity": 1, "tip_bonus": 0},
    {"name": "商用平炉烤箱", "time": 9, "cost": 200, "capacity": 1, "tip_bonus": 0},
    {"name": "链式履带烤炉", "time": 6, "cost": 550, "capacity": 2, "tip_bonus": 0},
    {"name": "意式窑烤炉", "time": 6, "cost": 1200, "capacity": 2, "tip_bonus": 0.15},
]

DIFFICULTY = {
    1: {"spawn": 7.0, "max": 4, "drink_rate": 0.3, "topping": [1, 2]},
    2: {"spawn": 6.0, "max": 5, "drink_rate": 0.4, "topping": [1, 2]},
    3: {"spawn": 5.0, "max": 6, "drink_rate": 0.5, "topping": [2, 3]},
    4: {"spawn": 4.0, "max": 7, "drink_rate": 0.6, "topping": [2, 3]},
    5: {"spawn": 3.5, "max": 8, "drink_rate": 0.7, "topping": [2, 3]},
}

TOPPING_LIST = ["cheese", "meat", "beef", "sausage"]
DRINK_LIST = ["cola", "sprite", "fanta"]

CUSTOMER_NAMES = [
    "小圆", "大熊", "阿May", "阿明", "小丽", "阿华", "奶茶", "豆豆",
    "桃子", "阿泽", "星星", "文文", "可乐", "薯条", "布丁", "麻薯",
    "咖啡", "奶盖", "芋圆", "波波", "芒果", "草莓", "葡萄", "柠檬",
    "芝士", "可可", "抹茶", "椰椰", "雪糕", "泡芙"
]

PATIENCE_RATE = 1.0
NORMAL_LINE = 80
ANGRY_LINE = 60

state = {
    "coin": 0,
    "finished": 0,
    "day": 1,
    "game_minutes": 720,
    "last_time_tick": time.time(),
    "customers": [],
    "board_busy": False,
    "oven_level": 0,
    "last_spawn": time.time(),
}


def get_oven_cfg():
    return OVEN_LEVELS[state["oven_level"]]


def get_diff():
    lv = min(state["oven_level"] + 1, 5)
    return DIFFICULTY[lv]


def format_game_time():
    hours = state["game_minutes"] // 60
    minutes = state["game_minutes"] % 60
    return f"第 {state['day']} 天 {hours:02d}:{minutes:02d}"


def gen_customer():
    name = random.choice(CUSTOMER_NAMES)
    cust_id = str(uuid.uuid4())
    order = []
    diff = get_diff()
    oven_cfg = get_oven_cfg()

    pizza_topping_count = random.choice(diff["topping"])
    toppings = random.sample(TOPPING_LIST, k=pizza_topping_count)
    order.append({
        "item_type": "pizza",
        "toppings": toppings,
        "status": "pending",
        "stage": "none",
        "placed": [],
        "making_id": None,
        "bake_start": 0,
        "bake_seconds": oven_cfg["time"],
        "bake_left": 0,
    })

    if random.random() < diff["drink_rate"]:
        drink_name = random.choice(DRINK_LIST)
        order.append({
            "item_type": "drink",
            "name": drink_name,
            "status": "pending",
        })

    shirt_color = random.choice(SHIRT_COLORS)
    hair_color = random.choice(HAIR_COLORS)
    accessory = random.choice(ACCESSORIES)

    return {
        "id": cust_id,
        "name": name,
        "patience": 100.0,
        "mood": "happy",
        "order": order,
        "payable": False,
        "shirt_color": shirt_color,
        "hair_color": hair_color,
        "accessory": accessory,
        "last_tick": time.time(),
    }


@app.route('/')
def index():
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    now = time.time()
    diff = get_diff()
    oven_cfg = get_oven_cfg()

    if now - state["last_time_tick"] >= 3:
        state["game_minutes"] += 10
        state["last_time_tick"] = now
        if state["game_minutes"] >= 1440:
            state["game_minutes"] -= 1440
            state["day"] += 1

    if now - state["last_spawn"] > diff["spawn"] and len(state["customers"]) < diff["max"]:
        state["customers"].append(gen_customer())
        state["last_spawn"] = now

    for c in state["customers"]:
        dt = now - c.get("last_tick", now)
        c["last_tick"] = now
        if c["mood"] == "leave":
            continue
        if dt > 0 and c["patience"] > 0:
            c["patience"] = max(0.0, c["patience"] - dt * PATIENCE_RATE)
            if c["patience"] > NORMAL_LINE:
                c["mood"] = "happy"
            elif c["patience"] > ANGRY_LINE:
                c["mood"] = "normal"
            elif c["patience"] > 0:
                c["mood"] = "angry"
            else:
                c["mood"] = "leave"

    baking_count = 0
    for c in state["customers"]:
        for it in c["order"]:
            if it["item_type"] == "pizza" and it["stage"] == "baking":
                baking_count += 1
                elapsed = now - it["bake_start"]
                it["bake_left"] = max(0, it["bake_seconds"] - elapsed)
                if elapsed >= it["bake_seconds"]:
                    it["stage"] = "baked"

    oven_busy = baking_count >= oven_cfg["capacity"]

    resp = {
        "coin": state["coin"],
        "finished": state["finished"],
        "game_time": format_game_time(),
        "customers": state["customers"],
        "board_busy": state["board_busy"],
        "oven_busy": oven_busy,
        "oven_level": state["oven_level"],
        "oven_name": oven_cfg["name"],
        "oven_capacity": oven_cfg["capacity"],
        "next_oven_cost": OVEN_LEVELS[state["oven_level"]+1]["cost"] if (state["oven_level"]+1 < len(OVEN_LEVELS)) else None,
    }
    return jsonify(resp)


@app.route("/api/start_make", methods=["POST"])
def start_make():
    data = request.get_json()
    cid = data["customer_id"]
    idx = data["item_index"]
    for c in state["customers"]:
        if c["id"] == cid:
            it = c["order"][idx]
            if it["status"] != "pending":
                return jsonify({"msg": "这个订单已经在处理了"})
            if it["item_type"] == "pizza":
                if state["board_busy"]:
                    return jsonify({"msg": "案板正在使用，稍等一下"})
                it["status"] = "making"
                it["making_id"] = str(uuid.uuid4())
                it["stage"] = "dough"
                it["placed"] = []
                state["board_busy"] = True
                return jsonify({
                    "msg": "开始制作 " + c["name"] + " 的披萨",
                    "making_id": it["making_id"]
                })
            else:
                it["status"] = "making"
                return jsonify({"msg": "开始制作饮料"})
    return jsonify({"msg": "找不到该顾客"})


@app.route("/api/act", methods=["POST"])
def api_act():
    data = request.get_json()
    action = data["action"]
    making_id = data.get("making_id")

    if action == "topping":
        target = data["target"]
        x = data["x"]
        y = data["y"]
        for c in state["customers"]:
            for it in c["order"]:
                if it.get("making_id") == making_id and it["stage"] in ("dough", "topping"):
                    if target not in it["toppings"]:
                        return jsonify({"msg": "订单不需要这个配料"})
                    if target in SINGLE_TOPPINGS:
                        if any(p["id"] == target for p in it["placed"]):
                            return jsonify({"msg": "这个配料已经铺好了"})
                    piece_id = target + "_" + uuid.uuid4().hex[:6]
                    it["placed"].append({"id": target, "piece_id": piece_id, "x": x, "y": y})
                    it["stage"] = "topping"
                    return jsonify({"msg": "放上" + target})
        return jsonify({"msg": "加料失败"})

    elif action == "bake":
        oven_cfg = get_oven_cfg()
        baking_count = 0
        for c in state["customers"]:
            for it in c["order"]:
                if it["item_type"] == "pizza" and it["stage"] == "baking":
                    baking_count += 1
        if baking_count >= oven_cfg["capacity"]:
            return jsonify({"msg": "烤箱已满，稍等"})

        for c in state["customers"]:
            for it in c["order"]:
                if it.get("making_id") == making_id and it["stage"] == "topping":
                    it["stage"] = "baking"
                    it["bake_start"] = time.time()
                    it["bake_left"] = it["bake_seconds"]
                    state["board_busy"] = False
                    return jsonify({"msg": "披萨送入烤箱！案板已空"})
        return jsonify({"msg": "还不能送烤箱"})

    elif action == "pack":
        for c in state["customers"]:
            for it in c["order"]:
                if it["item_type"] == "pizza" and it["stage"] == "baked":
                    it["stage"] = "packed"
                    it["status"] = "packed"
                    all_done = all(o["status"] == "packed" for o in c["order"])
                    if all_done:
                        c["payable"] = True
                    return jsonify({"msg": "披萨出炉打包好啦"})
        return jsonify({"msg": "没有烤好的披萨"})

    elif action == "brew":
        drink = data["target"]
        for c in state["customers"]:
            for it in c["order"]:
                if it["item_type"] == "drink" and it["name"] == drink and it["status"] == "pending":
                    it["status"] = "packed"
                    all_done = all(o["status"] == "packed" for o in c["order"])
                    if all_done:
                        c["payable"] = True
                    return jsonify({"msg": DRINK_CN.get(drink, drink) + "做好了"})
        return jsonify({"msg": "没有需要制作的" + DRINK_CN.get(drink, drink)})

    elif action == "serve":
        oven_cfg = get_oven_cfg()
        cid = data["customer_id"]
        for idx, c in enumerate(state["customers"]):
            if c["id"] == cid and c["payable"]:
                base_reward = 30
                patience_bonus = 15 if c["patience"] > ANGRY_LINE else 0
                tip = int(base_reward * oven_cfg["tip_bonus"])
                reward = base_reward + patience_bonus + tip
                state["coin"] += reward
                state["finished"] += 1
                del state["customers"][idx]
                return jsonify({"msg": "收到 " + str(reward) + " 金币", "reward": reward})
        return jsonify({"msg": "还不能结账"})

    return jsonify({"msg": "未知操作"})


@app.route("/api/upgrade_oven", methods=["POST"])
def upgrade_oven():
    if state["oven_level"] + 1 >= len(OVEN_LEVELS):
        return jsonify({"msg": "烤箱已经满级"})
    next_lv = state["oven_level"] + 1
    cost = OVEN_LEVELS[next_lv]["cost"]
    if state["coin"] < cost:
        return jsonify({"msg": "金币不足，需要" + str(cost)})
    state["coin"] -= cost
    state["oven_level"] = next_lv
    oven_cfg = get_oven_cfg()
    for c in state["customers"]:
        for it in c["order"]:
            if it["item_type"] == "pizza" and it["stage"] == "none":
                it["bake_seconds"] = oven_cfg["time"]
    return jsonify({"msg": "升级成功！" + OVEN_LEVELS[next_lv]["name"]})


DRINK_CN = {"cola": "可乐", "sprite": "雪碧", "fanta": "芬达"}

if __name__ == "__main__":
    app.run(debug=True, port=5000)