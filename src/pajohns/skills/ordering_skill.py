"""
OrderingSkill — Papa John's 对话式点餐技能

供 AI Agent 调用，封装完整的点餐状态机。
每个方法都返回格式化的字符串，直接呈现给用户。
"""
from __future__ import annotations

from typing import Optional, List, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types.deals import DealContext


# ─────────────────────────────────────────────
# 内部常量：instruction group 的语义映射
# ─────────────────────────────────────────────
_GROUP_LABELS = {
    1: "Sauce Portion",
    2: "Cheese",
    3: "Bake",
    4: "Cut",
}

# SKU 中 typeId 到 CrustType 名称的映射（从 available_types 动态补全）
_SKU_TYPE_MAP = {
    "1": "Original Crust",
    "2": "Thin Crust",
    "781": "New York Style Crust",
}

# ─────────────────────────────────────────────
# PizzaConfig：单张披萨的配置状态
# ─────────────────────────────────────────────
class PizzaConfig:
    """保存用户对单张披萨的选择。"""
    def __init__(self, product_group_id: str, default_sku: str, default_toppings: List[int]):
        self.product_group_id = product_group_id
        self.sku = default_sku                    # 根据 crust 选择自动更新
        self.sauce_id: Optional[int] = None
        self.toppings: List[int] = list(default_toppings)  # 预填招牌配料
        self.instructions: List[Dict] = []        # [{groupId, detailId}]
        self.product_modification_codes: List[str] = []  # 付费升级 code
        self.is_signature: bool = bool(default_toppings)

    def to_payload(self) -> Dict[str, Any]:
        return {
            "sku": self.sku,
            "productGroupId": self.product_group_id,
            "quantity": 1,
            "sauceId": self.sauce_id,
            "sectionWhole": {"toppings": self.toppings},
            "sectionOne": {"toppings": []},
            "sectionTwo": {"toppings": []},
            "instructions": self.instructions,
            "productModificationCodes": self.product_modification_codes,
            "sides": [],
            "papaSized": False,
            "productConfigurationId": 0,
        }


# ─────────────────────────────────────────────
# OrderingSkill 主类
# ─────────────────────────────────────────────
class OrderingSkill:
    """
    Agent-Ready 的点餐技能。

    生命周期：
        1. 门店确认
        2. 全量套餐展示
        3. 选定 Deal → 加载上下文
        4. 逐张披萨配置（Size/Crust/Flavor/Cut/Sauce/Bake/Cheese/Toppings）
        5. 加购 + 价格确认
        6. 生成 PayPal 支付链接
    """

    def __init__(self, client: 'PajohnsClient'):
        self.client = client
        # 运行时状态
        self.current_store_id: Optional[int] = None
        self.current_deal_id: Optional[int] = None
        self.deal_context: Optional['DealContext'] = None
        self.pizza_configs: List[PizzaConfig] = []
        self.current_pizza_index: int = 0   # 当前正在配置第几张
        self.promo_code: Optional[str] = None

    # ══════════════════════════════════════
    # Phase 1：门店
    # ══════════════════════════════════════

    def get_or_confirm_store(self) -> str:
        """有会话上下文时，询问用户是否确认该门店。"""
        sid = self.client.session_data.get("store_id")
        if not sid:
            return (
                "🏪 您好！我需要先确认您的取餐门店。\n"
                "请告诉我您的邮编（ZIP Code），我来帮您找附近的门店。"
            )
        # 尝试获取门店详情
        store = self.client.store.get_details(int(sid))
        if store and store.address:
            addr = f"{store.address.address1}, {store.address.city}"
            self.current_store_id = int(sid)
            return (
                f"🏪 检测到您上次使用的门店：\n"
                f"  **#{sid}** — {addr}\n\n"
                f"请问是这家门店吗？（是 / 不是，我需要重新选）"
            )
        return "🏪 请告诉我您的邮编，我来帮您找附近的门店。"

    def search_stores(self, zip_code: str) -> str:
        """搜索附近门店并格式化展示。"""
        stores = self.client.store.search(zip_code)
        if not stores:
            return f"😕 在邮编 {zip_code} 附近没有找到 Papa John's 门店，请换一个邮编试试。"
        lines = [f"📍 在 **{zip_code}** 附近找到以下门店，请告诉我您选哪一家（输入序号或 ID）：\n"]
        for i, s in enumerate(stores, 1):
            addr = f"{s.address.address1}, {s.address.city}" if s.address else "地址未知"
            lines.append(f"  {i}. **#{s.store_id}** — {addr}")
        return "\n".join(lines)

    def set_store(self, store_id: int) -> str:
        """确认并切换门店，返回确认信息。"""
        store = self.client.store.get_details(store_id)
        if not store:
            return f"❌ 找不到 ID 为 {store_id} 的门店，请重试。"
        self.current_store_id = store_id
        self.client.session_data["store_id"] = store_id
        self.client.cart.empty()
        addr = f"{store.address.address1}, {store.address.city}" if store.address else ""
        return f"✅ 已切换到门店 **#{store_id}** — {addr}\n\n正在为您加载今日优惠菜单..."

    # ══════════════════════════════════════
    # Phase 2：套餐列表
    # ══════════════════════════════════════

    def get_all_deals(self, hint: str = "") -> str:
        """获取当前门店全量套餐，可根据 hint 进行智能推荐。"""
        sid = self.current_store_id or self.client.session_data.get("store_id")
        if not sid:
            return "⚠️ 请先确认门店再查看优惠。"

        deals = self.client.deals.get_by_store(int(sid))
        if not deals:
            return "😕 该门店当前没有可用优惠。"

        # 若用户有提示，优先推荐匹配的，但全量展示
        lines = ["🎉 **当前门店全量优惠列表**（输入序号或 Deal ID 选择）：\n"]
        for i, d in enumerate(deals, 1):
            price_str = f" — {d.display_price}" if d.display_price else ""
            lines.append(f"  {i}. **[{d.deal_id}]** {d.title}{price_str}")
            if d.description:
                lines.append(f"       _{d.description[:80]}..._" if len(d.description) > 80 else f"       _{d.description}_")

        if hint:
            lines.append(f"\n💡 根据您的需求「{hint}」，我推荐关注包含 Pizza 或 Bundle 类型的套餐。")

        return "\n".join(lines)

    # ══════════════════════════════════════
    # Phase 3：选定 Deal，加载上下文
    # ══════════════════════════════════════

    def select_deal(self, deal_id: int, promo_code: str = "") -> str:
        """选定套餐，加载完整上下文，返回点餐引导词。"""
        self.current_deal_id = deal_id
        self.promo_code = promo_code
        self.pizza_configs = []
        self.current_pizza_index = 0

        ctx = self.client.deals.get_deal_context(deal_id)
        if not ctx:
            return f"❌ 加载套餐 {deal_id} 失败，请重试。"
        self.deal_context = ctx

        # 初始化每张披萨的默认配置
        # 注意：step.quantity 是「最多可加」的上限，起点始终是 1 张（用户自行追加）
        config = ctx.deal_config
        total_pizzas = len(config.steps) if config.steps else 1

        for step in config.steps:
            # 每个 step 最少初始化 1 张
            pg_id = step.product_group_ids[0]
            pg = next((g for g in config.product_groups if g.product_group_id == pg_id), None)
            default_sku = pg.product_skus[0] if pg and pg.product_skus else ""
            default_toppings = pg.default_topping_ids or [] if pg else []
            self.pizza_configs.append(PizzaConfig(pg_id, default_sku, default_toppings))

        # 激活优惠码
        if promo_code:
            res = self.client.post_trpc("cart.applyPromoCode", {
                "promoCode": promo_code,
                "currentCartState": self.client.cart._prepare_cart_payload()
            })
            if res.status_code == 200:
                self.client.cart._handle_cart_response(
                    res.json().get("result", {}).get("data", {})
                )

        lines = [
            f"🍕 **{config.title}**",
            f"_{config.description}_\n" if config.description else "",
            f"此套餐包含 **{total_pizzas} 张大披萨**，现在开始配置第 1 张。\n",
        ]
        lines.append(self.get_pizza_options(0))
        return "\n".join(lines)

    # ══════════════════════════════════════
    # Phase 4：Pizza Builder — 全量选项
    # ══════════════════════════════════════

    def get_pizza_options(self, pizza_index: int = None) -> str:
        """返回第 N 张披萨的所有可配置项（全量展示）。"""
        if pizza_index is None:
            pizza_index = self.current_pizza_index
        if not self.deal_context:
            return "⚠️ 请先选定套餐。"

        ctx = self.deal_context
        cfg = self.pizza_configs[pizza_index] if pizza_index < len(self.pizza_configs) else None
        total = len(self.pizza_configs)

        lines = [f"\n🍕 **第 {pizza_index + 1} 张披萨配置**（共 {total} 张）"]

        if cfg and cfg.is_signature:
            # 内置招牌配方
            topping_map = self._build_topping_map()
            default_names = [topping_map.get(tid, str(tid)) for tid in cfg.toppings]
            lines.append(f"\n✨ 此选项为**招牌配方**，预设配料：{', '.join(default_names)}")
            lines.append("   如需修改配料，请告知我。\n")

        # 1. SIZE（套餐固定为 Large，但告知用户）
        lines.append("**① Size（尺寸）**")
        lines.append("   ▸ Large（大号）— 套餐固定，8 片切法\n")

        # 2. CRUST（基础 + 付费升级）
        lines.append("**② Crust（饼底类型）**")
        pg_id = self.pizza_configs[pizza_index].product_group_id if pizza_index < len(self.pizza_configs) else "cyo"
        pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == pg_id), None)
        if pg and pg.available_types:
            lines.append("   基础选项（免费）：")
            for t in pg.available_types:
                lines.append(f"   ▸ {t.name}（ID: {t.id}）")
        if ctx.premium_crusts:
            lines.append("   升级选项（付费）：")
            for key, crusts in ctx.premium_crusts.items():
                if "-4" in key:
                    for cr in crusts:
                        lines.append(f"   ▸ 💎 {cr.name}（+${cr.price:.0f}，Code: {cr.code}）")
        lines.append("")

        # 3. CRUST FLAVOR（边缘风味）
        lines.append("**③ Crust Flavor（边缘风味）**")
        if ctx.crust_flavors:
            lines.append("   可选付费升级：")
            for key, flavors in ctx.crust_flavors.items():
                if "-4" in key:
                    for f in flavors:
                        lines.append(f"   ▸ 💎 {f.name}（+${f.price:.0f}，Code: {f.code}）")
        else:
            lines.append("   ▸ 无（该门店暂无边缘风味选项）")
        lines.append("")

        # 4. CUT / BAKE / SAUCE PORTION / CHEESE（从 available_instructions 读取）
        if pg and pg.available_instructions:
            group_order = [4, 3, 1, 2]  # Cut, Bake, Sauce Portion, Cheese
            emoji_map = {4: "④", 3: "⑤", 1: "⑥", 2: "⑦"}
            name_map = {4: "Cut（切割方式）", 3: "Bake（烘焙程度）", 1: "Sauce Portion（底酱用量）", 2: "Cheese（奶酪用量）"}
            for gid in group_order:
                grp = next((g for g in pg.available_instructions if g.id == gid), None)
                if grp:
                    label = f"**{emoji_map[gid]} {name_map[gid]}**"
                    lines.append(label)
                    for ins in grp.instructions:
                        default_mark = "（默认）" if ins.id == grp.default_instruction_id else ""
                        lines.append(f"   ▸ {ins.name}{default_mark}（detail ID: {ins.id}）")
                    lines.append("")

        # 5. SAUCE（底酱品种）
        lines.append("**⑧ Sauce（底酱种类）**")
        for s in ctx.sauces:
            lines.append(f"   ▸ {s.title}（ID: {s.id}）— {s.description or ''}")
        lines.append("")

        # 6. MEATS & VEGGIES（配料）
        topping_map = self._build_topping_map()
        if ctx.toppings:
            meats_label = "**⑨ Meats（肉类配料）**"
            veggies_label = "**⑩ Veggies & Others（蔬菜及其他）**"
            meats = []
            veggies = []
            cheese_extras = []

            for cat_name, t_list in ctx.toppings.non_cheese_toppings.items():
                for t in t_list:
                    entry = f"   ▸ {t.title}（ID: {t.topping_id}）"
                    low = cat_name.lower()
                    if "meat" in low or "chicken" in low or "bacon" in low or "beef" in low or "sausage" in low or "anchov" in low or "steak" in low:
                        meats.append(entry)
                    else:
                        veggies.append(entry)

            if ctx.toppings.cheese_toppings:
                lines.append("**（额外奶酪）**")
                for t in ctx.toppings.cheese_toppings:
                    lines.append(f"   ▸ {t.title}（ID: {t.topping_id}）")
                lines.append("")

            lines.append(meats_label)
            lines.extend(meats or ["   ▸ 暂无"])
            lines.append("")
            lines.append(veggies_label)
            lines.extend(veggies or ["   ▸ 暂无"])
            lines.append("")

        lines.append("---")
        lines.append("📝 请依次告诉我您的选择，或者直接描述（例如：「薄脆底、培根+蘑菇、Well Done」）")
        return "\n".join(lines)

    def explain_option(self, option_name: str) -> str:
        """解释某个选项的差异（用户问'XX 和 XX 有什么区别'时调用）。"""
        explanations = {
            "original crust": "经典手拍厚底，口感厚实有嚼劲，是 Papa John's 的招牌底。",
            "thin crust": "薄脆型，饼底更薄更脆，配料的味道更突出。",
            "new york style": "纽约风格大薄底，边缘偏薄，中心扎实，可折叠食用。",
            "epic stuffed crust": "芝士塞边！饼边内部填满拉丝奶酪，+$4 的灵魂升级。",
            "well done": "Well Done 烤制时间更长，饼底更脆、更焦黄，喜欢脆口的推荐。",
            "normal bake": "标准烘焙，饼底软硬适中，最经典的口感。",
            "square cut": "方形切法，切成小方格，适合多人分享。",
            "normal cut": "标准三角形切法，8 片。",
            "clean cut": "切片后不交叉摆放，每片独立，适合外带。",
            "no cut": "不切割，整块披萨。",
            "garlic parmesan cheese": "帕玛森蒜香边缘风味，边缘涂上大蒜黄油和帕玛森芝士，香气浓郁，+$4。",
        }
        key = option_name.lower()
        for k, v in explanations.items():
            if k in key:
                return f"🔍 **{option_name}**：{v}"
        return f"🔍 关于「{option_name}」：抱歉暂时没有详细说明，您可以参考官网描述或直接选择。"

    def configure_pizza(self, pizza_index: int, config: Dict[str, Any]) -> str:
        """
        保存用户对第 N 张披萨的配置，并返回下一步提示。

        config 格式：
        {
            "crust_type_id": 1,           # 基础饼底 ID
            "crust_mod_code": None,       # 付费升级 code（如 "EpicCheeseStuffing"）
            "crust_flavor_code": None,    # 边缘风味 code
            "cut_detail_id": 10,          # Cut 的 detail ID
            "sauce_id": 429,              # 底酱 ID
            "bake_detail_id": 58,         # Bake 的 detail ID
            "cheese_detail_id": 5,        # Cheese 的 detail ID
            "sauce_portion_detail_id": 1, # Sauce Portion 的 detail ID
            "topping_ids": [35, 48],      # 配料 ID 列表
        }
        """
        if pizza_index >= len(self.pizza_configs):
            return "❌ 披萨序号超出范围。"

        pc = self.pizza_configs[pizza_index]

        # 更新 SKU（根据 crust_type_id 选择 SKU）
        crust_type_id = config.get("crust_type_id", 1)
        if self.deal_context:
            pg = next(
                (g for g in self.deal_context.deal_config.product_groups if g.product_group_id == pc.product_group_id),
                None
            )
            if pg and pg.product_skus:
                # SKU 格式 1-{typeId}-4-83，找匹配的
                matching = [s for s in pg.product_skus if f"-{crust_type_id}-" in s]
                pc.sku = matching[0] if matching else pg.product_skus[0]

        # 底酱
        pc.sauce_id = config.get("sauce_id", 429)

        # 制作说明（Bake, Cut, Sauce Portion, Cheese）
        pc.instructions = []
        if config.get("bake_detail_id"):
            pc.instructions.append({"groupId": 3, "detailId": config["bake_detail_id"]})
        if config.get("cut_detail_id"):
            pc.instructions.append({"groupId": 4, "detailId": config["cut_detail_id"]})
        if config.get("sauce_portion_detail_id"):
            pc.instructions.append({"groupId": 1, "detailId": config["sauce_portion_detail_id"]})
        if config.get("cheese_detail_id"):
            pc.instructions.append({"groupId": 2, "detailId": config["cheese_detail_id"]})

        # 配料（用户指定的覆盖默认）
        if "topping_ids" in config:
            pc.toppings = config["topping_ids"]

        # 付费升级 codes
        pc.product_modification_codes = []
        if config.get("crust_mod_code"):
            pc.product_modification_codes.append(config["crust_mod_code"])
        if config.get("crust_flavor_code"):
            pc.product_modification_codes.append(config["crust_flavor_code"])

        # 判断是否还有下一张
        next_index = pizza_index + 1
        if next_index < len(self.pizza_configs):
            self.current_pizza_index = next_index
            return (
                f"✅ 第 {pizza_index + 1} 张披萨配置已保存！\n\n"
                + self.get_pizza_options(next_index)
            )
        else:
            self.current_pizza_index = pizza_index
            return (
                f"✅ 第 {pizza_index + 1} 张披萨配置已保存！\n\n"
                f"所有 {len(self.pizza_configs)} 张披萨已配置完成。\n"
                f"输入「**加购**」或「**确认加入购物车**」，我来为您执行并展示价格。"
            )

    # ══════════════════════════════════════
    # Phase 5：加购 + 价格确认
    # ══════════════════════════════════════

    def add_to_cart(self) -> str:
        """执行加购，返回成功价格或详细错误信息。"""
        if not self.current_deal_id or not self.pizza_configs:
            return "⚠️ 请先完成披萨配置再加购。"

        products = [pc.to_payload() for pc in self.pizza_configs]

        try:
            result = self.client.cart.add_deal(
                deal_id=self.current_deal_id,
                quantity=1,
                options={"products": products},
                promo_code=self.promo_code or ""
            )
            if result:
                total = result.grand_total or 0
                lines = [
                    "🎉 **加购成功！**",
                    "",
                    f"💰 **当前购物车总价：${total:.2f}**",
                    "",
                    "---",
                    "如果价格没问题，请输入「**生成支付链接**」或「**PayPal 付款**」完成下单。",
                    "如需修改，请告知我哪张披萨需要调整。"
                ]
                return "\n".join(lines)
            else:
                return "❌ 加购失败，服务端未返回有效数据，请检查配置后重试。"
        except Exception as e:
            err = str(e)
            return (
                f"❌ **加购失败**\n\n"
                f"错误信息：`{err}`\n\n"
                f"常见原因：\n"
                f"- 套餐配置不符合当前优惠要求（如最少张数、配料限制）\n"
                f"- 门店当前不提供此套餐\n\n"
                f"请告知您想如何调整，或我来提供修改建议。"
            )

    # ══════════════════════════════════════
    # Phase 6：支付链接
    # ══════════════════════════════════════

    def get_payment_link(self) -> str:
        """生成 PayPal 支付链接。"""
        try:
            url = self.client.checkout.get_paypal_link()
            if url:
                return (
                    f"✅ **PayPal 支付链接已生成！**\n\n"
                    f"🔗 {url}\n\n"
                    f"请点击链接完成支付，支付完成后订单将自动确认。"
                )
            return "❌ 生成支付链接失败，可能是 Token 已过期，请重新登录后重试。"
        except Exception as e:
            return f"❌ 生成支付链接时出错：{str(e)}"

    # ══════════════════════════════════════
    # 内部工具方法
    # ══════════════════════════════════════

    def _build_topping_map(self) -> Dict[int, str]:
        """从 deal_context 构建 {topping_id: name} 映射。"""
        tm = {}
        if not self.deal_context or not self.deal_context.toppings:
            return tm
        t = self.deal_context.toppings
        for top in t.cheese_toppings:
            tm[top.topping_id] = top.title
        for cat_list in t.non_cheese_toppings.values():
            for top in cat_list:
                tm[top.topping_id] = top.title
        return tm

    def get_order_summary(self) -> str:
        """返回当前购物车所有披萨配置的文字摘要，供用户确认。"""
        if not self.pizza_configs:
            return "购物车为空。"
        topping_map = self._build_topping_map()
        # 构建底酱映射
        sauce_map = {}
        if self.deal_context:
            for s in self.deal_context.sauces:
                sauce_map[s.id] = s.title
        lines = ["📋 **您的订单摘要**\n"]
        for i, pc in enumerate(self.pizza_configs, 1):
            topping_names = [topping_map.get(tid, str(tid)) for tid in pc.toppings]
            mod_str = f" + {', '.join(pc.product_modification_codes)}" if pc.product_modification_codes else ""
            sauce_name = sauce_map.get(pc.sauce_id, str(pc.sauce_id)) if pc.sauce_id else "（未选）"
            lines.append(f"  **🍕 披萨 {i}**（SKU: {pc.sku}{mod_str}）")
            lines.append(f"     配料：{', '.join(topping_names) or '（默认招牌）'}")
            lines.append(f"     底酱：{sauce_name}")
            lines.append("")
        return "\n".join(lines)
