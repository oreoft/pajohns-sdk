"""
OrderingSkill — Papa John's Conversational Ordering Skill

Designed for AI Agents to encapsulate the full ordering state machine.
All methods return formatted strings for direct presentation to the user.
"""
from __future__ import annotations

from typing import Optional, List, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types.deals import DealContext


# ─────────────────────────────────────────────
# Internal Constants: Semantic mapping for instruction groups
# ─────────────────────────────────────────────
_GROUP_LABELS = {
    1: "Sauce Portion",
    2: "Cheese",
    3: "Bake",
    4: "Cut",
}

# Mapping of typeId in SKU to CrustType names (dynamically filled from available_types)
_SKU_TYPE_MAP = {
    "1": "Original Crust",
    "2": "Thin Crust",
    "781": "New York Style Crust",
}

# ─────────────────────────────────────────────
# PizzaConfig: State for a single pizza
# ─────────────────────────────────────────────
class PizzaConfig:
    """Stores user choices for a single pizza."""
    def __init__(self, product_group_id: str, default_sku: str, default_toppings: List[int]):
        self.product_group_id = product_group_id
        self.sku = default_sku                    # Automatically updated based on crust choice
        self.sauce_id: Optional[int] = None
        self.toppings: List[int] = list(default_toppings)  # Pre-filled for signature pizzas
        self.instructions: List[Dict] = []        # [{groupId, detailId}]
        self.product_modification_codes: List[str] = []  # Paid upgrade codes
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
# OrderingSkill Main Class
# ─────────────────────────────────────────────
class OrderingSkill:
    """
    Agent-Ready Ordering Skill.

    Lifecycle:
        1. Store confirmation
        2. Full deals presentation
        3. Deal selection -> Context loading
        4. Step-by-step pizza configuration (Size/Crust/Flavor/Cut/Sauce/Bake/Cheese/Toppings)
        5. Add to cart + Price confirmation
        6. Generate PayPal payment link
    """

    def __init__(self, client: 'PajohnsClient'):
        self.client = client
        # Runtime state
        self.current_store_id: Optional[int] = None
        self.current_deal_id: Optional[int] = None
        self.deal_context: Optional['DealContext'] = None
        self.pizza_configs: List[PizzaConfig] = []
        self.current_pizza_index: int = 0   # Track which pizza is being configured
        self.promo_code: Optional[str] = None

    # ══════════════════════════════════════
    # Phase 1: Store
    # ══════════════════════════════════════

    def get_or_confirm_store(self) -> str:
        """Asks the user to confirm the store if session context exists."""
        sid = self.client.session_data.get("store_id")
        if not sid:
            return (
                "🏪 Hello! I need to confirm your pickup store first.\n"
                "Please provide your ZIP Code, and I'll find nearby stores for you."
            )
        
        store = self.client.store.get_details(int(sid))
        if store and store.address:
            addr = f"{store.address.address1}, {store.address.city}"
            self.current_store_id = int(sid)
            return (
                f"🏪 I detected your last used store:\n"
                f"  **#{sid}** — {addr}\n\n"
                f"Is this the correct store? (Yes / No, I want to change it)"
            )
        return "🏪 Please provide your ZIP Code to find a store."

    def search_stores(self, zip_code: str) -> str:
        """Searches for nearby stores and formats the display."""
        stores = self.client.store.search(zip_code)
        if not stores:
            return f"😕 No Papa John's stores found near **{zip_code}**. Please try another ZIP."
        
        lines = [f"📍 Found the following stores near **{zip_code}**. Please tell me which one you choose (Enter index or ID):\n"]
        for i, s in enumerate(stores, 1):
            addr = f"{s.address.address1}, {s.address.city}" if s.address else "Unknown address"
            lines.append(f"  {i}. **#{s.store_id}** — {addr}")
        return "\n".join(lines)

    def set_store(self, store_id: int) -> str:
        """Confirms and switches to the specified store."""
        store = self.client.store.get_details(store_id)
        if not store:
            return f"❌ Store ID **#{store_id}** not found. Please try again."
        
        self.current_store_id = store_id
        self.client.session_data["store_id"] = store_id
        self.client.cart.empty()
        addr = f"{store.address.address1}, {store.address.city}" if store.address else ""
        return f"✅ Switched to store **#{store_id}** — {addr}\n\nLoading today's deals for you..."

    # ══════════════════════════════════════
    # Phase 2: Deals
    # ══════════════════════════════════════

    def get_all_deals(self, hint: str = "") -> str:
        """Lists all deals for the current store, with optional AI recommendation."""
        sid = self.current_store_id or self.client.session_data.get("store_id")
        if not sid:
            return "⚠️ Please confirm your store before viewing deals."

        deals = self.client.deals.get_by_store(int(sid))
        if not deals:
            return "😕 No deals available at this store currently."

        lines = ["🎉 **Available Deals at this Store** (Enter index or Deal ID to select):\n"]
        for i, d in enumerate(deals, 1):
            price_str = f" — {d.display_price}" if d.display_price else ""
            lines.append(f"  {i}. **[{d.deal_id}]** {d.title}{price_str}")
            if d.description:
                desc = d.description[:80] + "..." if len(d.description) > 80 else d.description
                lines.append(f"       _{desc}_")

        if hint:
            lines.append(f"\n💡 Based on your request '{hint}', I recommend looking at Pizza or Bundle deals.")

        return "\n".join(lines)

    # ══════════════════════════════════════
    # Phase 3: Selection & Context
    # ══════════════════════════════════════

    def select_deal(self, deal_id: int, promo_code: str = "") -> str:
        """Selects a deal, loads full context, and returns a greeting for configuration."""
        self.current_deal_id = deal_id
        self.promo_code = promo_code
        self.pizza_configs = []
        self.current_pizza_index = 0

        ctx = self.client.deals.get_deal_context(deal_id)
        if not ctx:
            return f"❌ Failed to load deal {deal_id}. Please try again."
        self.deal_context = ctx

        config = ctx.deal_config
        
        # 1. Initialize PizzaConfigs correctly
        # We need to look at each step to see what's required.
        for step in config.steps:
            # For each unit in quantity, we need a config
            for _ in range(step.quantity or 1):
                # Pick the first PG as the initial default, but we'll show all options in UI
                if not step.product_group_ids:
                    continue
                
                pg_id = step.product_group_ids[0]
                pg = next((g for g in config.product_groups if g.product_group_id == pg_id), None)
                
                if pg:
                    default_sku = ""
                    if isinstance(pg.product_skus, list) and pg.product_skus:
                        default_sku = pg.product_skus[0]
                    elif isinstance(pg.product_skus, dict) and pg.product_skus:
                        default_sku = list(pg.product_skus.values())[0]
                    
                    default_toppings = pg.default_topping_ids or []
                    self.pizza_configs.append(PizzaConfig(pg_id, default_sku, default_toppings))

        # 2. Apply promo code if provided
        if promo_code:
            self.client.cart.apply_promo(promo_code)

        total_pizzas = len(self.pizza_configs)
        lines = [
            f"🍕 **{config.title}**",
            f"_{config.description}_\n" if config.description else "",
            f"This deal includes **{total_pizzas} Pizza(s)**. Let's configure Pizza #1.\n",
        ]
        lines.append(self.get_pizza_options(0))
        return "\n".join(lines)

    # ══════════════════════════════════════
    # Phase 4: Pizza Builder
    # ══════════════════════════════════════

    def get_pizza_options(self, pizza_index: int = None) -> str:
        """Returns all configurable options for Pizza #N, including all available specialty styles."""
        if pizza_index is None:
            pizza_index = self.current_pizza_index
        if not self.deal_context:
            return "⚠️ Please select a deal first."

        ctx = self.deal_context
        total = len(self.pizza_configs)
        if pizza_index >= total:
            return "❌ Pizza index out of range."
        
        cfg = self.pizza_configs[pizza_index]
        step_idx = 0
        current_count = 0
        for i, step in enumerate(ctx.deal_config.steps):
            current_count += (step.quantity or 1)
            if pizza_index < current_count:
                step_idx = i
                break
        
        target_step = ctx.deal_config.steps[step_idx]
        lines = [f"\n🍕 **Pizza #{pizza_index + 1} Configuration** (out of {total})"]

        # 0. Signature Style Selection
        if len(target_step.product_group_ids) > 1:
            lines.append("**⓪ Choose your Pizza Style**")
            for pg_id in target_step.product_group_ids:
                pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == pg_id), None)
                if pg:
                    mark = " (Current)" if cfg.product_group_id == pg_id else ""
                    lines.append(f"   ▸ **{pg.title}**{mark} (Style ID: {pg_id})")
            lines.append("")

        if cfg.is_signature:
            topping_map = self._build_topping_map()
            default_names = [topping_map.get(tid, str(tid)) for tid in cfg.toppings]
            lines.append(f"✨ Style: **{cfg.product_group_id.replace('-', ' ').title()}**")
            lines.append(f"   Recipe includes: {', '.join(default_names)}")
            lines.append("   Feel free to tell me if you'd like to modify these.\n")

        # 1. SIZE
        lines.append("**① Size**")
        lines.append("   ▸ Large — Fixed for this deal, 8-slice cut\n")

        # 2. CRUST
        lines.append("**② Crust Type**")
        pg_id = self.pizza_configs[pizza_index].product_group_id if pizza_index < len(self.pizza_configs) else "cyo"
        pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == pg_id), None)
        if pg and pg.available_types:
            lines.append("   Standard Options (Free):")
            for t in pg.available_types:
                lines.append(f"   ▸ {t.name} (ID: {t.id})")
        if ctx.premium_crusts:
            lines.append("   Premium Options (Paid):")
            for key, crusts in ctx.premium_crusts.items():
                if "-4" in key:
                    for cr in crusts:
                        lines.append(f"   ▸ 💎 {cr.name} (+${cr.price:.2f}, Code: {cr.code})")
        lines.append("")

        # 3. CRUST FLAVOR
        lines.append("**③ Crust Flavor**")
        if ctx.crust_flavors:
            lines.append("   Flavor Upgrades (Paid):")
            for key, flavors in ctx.crust_flavors.items():
                if "-4" in key:
                    for f in flavors:
                        lines.append(f"   ▸ 💎 {f.name} (+${f.price:.2f}, Code: {f.code})")
        else:
            lines.append("   ▸ None (Not available at this store)")
        lines.append("")

        # 4. CUT / BAKE / SAUCE PORTION / CHEESE
        if pg and pg.available_instructions:
            group_order = [4, 3, 1, 2]  # Cut, Bake, Sauce Portion, Cheese
            emoji_map = {4: "④", 3: "⑤", 1: "⑥", 2: "⑦"}
            name_map = {4: "Cut", 3: "Bake", 1: "Sauce Portion", 2: "Cheese"}
            for gid in group_order:
                grp = next((g for g in pg.available_instructions if g.id == gid), None)
                if grp:
                    label = f"**{emoji_map[gid]} {name_map[gid]}**"
                    lines.append(label)
                    for ins in grp.instructions:
                        default_mark = " (Default)" if ins.id == grp.default_instruction_id else ""
                        lines.append(f"   ▸ {ins.name}{default_mark} (detail ID: {ins.id})")
                    lines.append("")

        # 5. SAUCE
        lines.append("**⑧ Sauce Type**")
        for s in ctx.sauces:
            lines.append(f"   ▸ {s.title} (ID: {s.id}) — {s.description or ''}")
        lines.append("")

        # 6. TOPPINGS
        if ctx.toppings:
            lines.append("**⑨ Meats**")
            for cat_name, t_list in ctx.toppings.non_cheese_toppings.items():
                low = cat_name.lower()
                if any(x in low for x in ["meat", "chicken", "bacon", "beef", "sausage", "anchov", "steak"]):
                    for t in t_list:
                        lines.append(f"   ▸ {t.title} (ID: {t.topping_id})")
            
            lines.append("\n**⑩ Veggies & Others**")
            for cat_name, t_list in ctx.toppings.non_cheese_toppings.items():
                low = cat_name.lower()
                if not any(x in low for x in ["meat", "chicken", "bacon", "beef", "sausage", "anchov", "steak"]):
                    for t in t_list:
                        lines.append(f"   ▸ {t.title} (ID: {t.topping_id})")

            if ctx.toppings.cheese_toppings:
                lines.append("\n**⑪ Extra Cheese**")
                for t in ctx.toppings.cheese_toppings:
                    lines.append(f"   ▸ {t.title} (ID: {t.topping_id})")
                lines.append("")

        lines.append("---")
        lines.append("📝 Please tell me your choices or describe your pizza (e.g., 'Thin Crust, Bacon & Mushroom, Well Done')")
        return "\n".join(lines)

    def explain_option(self, option_name: str) -> str:
        """Explains the difference between options (used when users ask 'What is the difference between X and Y?')."""
        explanations = {
            "original crust": "Our signature hand-tossed dough, thick and chewy.",
            "thin crust": "A thinner, crispier crust that lets the flavor of the toppings shine.",
            "new york style": "Large, thin, and wide slices that are perfect for folding.",
            "epic stuffed crust": "Cheese stuffed inside the crust edge! A $4 upgrade for cheese lovers.",
            "well done": "Baked longer for a crispier, golden-brown crust.",
            "normal bake": "Standard baking time for a classic texture.",
            "square cut": "Cut into small square party pieces instead of wedges.",
            "normal cut": "Standard 8-slice wedge cut.",
            "clean cut": "Carefully cut so slices are separated clearly, ideal for transport.",
            "no cut": "The pizza is served whole, not sliced.",
            "garlic parmesan cheese": "Crust edge brushed with garlic butter and topped with Parmesan cheese. A $4 aromatic upgrade.",
        }
        key = option_name.lower()
        for k, v in explanations.items():
            if k in key:
                return f"🔍 **{option_name}**: {v}"
        return f"🔍 About '{option_name}': I don't have a detailed description yet, but you can choose it to see its impact."

    def configure_pizza(self, pizza_index: int, config: Dict[str, Any]) -> str:
        """Saves configuration for Pizza #N and returns the next step."""
        if pizza_index >= len(self.pizza_configs):
            return "❌ Pizza index out of range."

        pc = self.pizza_configs[pizza_index]

        # Update SKU based on crust choice
        crust_type_id = config.get("crust_type_id", 1)
        if self.deal_context:
            pg = next((g for g in self.deal_context.deal_config.product_groups if g.product_group_id == pc.product_group_id), None)
            if pg and pg.product_skus:
                matching = [s for s in pg.product_skus if f"-{crust_type_id}-" in s]
                pc.sku = matching[0] if matching else pg.product_skus[0]

        # Sauce
        pc.sauce_id = config.get("sauce_id", 429)

        # Instructions
        pc.instructions = []
        if config.get("bake_detail_id"): pc.instructions.append({"groupId": 3, "detailId": config["bake_detail_id"]})
        if config.get("cut_detail_id"): pc.instructions.append({"groupId": 4, "detailId": config["cut_detail_id"]})
        if config.get("sauce_portion_detail_id"): pc.instructions.append({"groupId": 1, "detailId": config["sauce_portion_detail_id"]})
        if config.get("cheese_detail_id"): pc.instructions.append({"groupId": 2, "detailId": config["cheese_detail_id"]})

        # Toppings
        if "topping_ids" in config:
            pc.toppings = config["topping_ids"]

        # Modification Codes
        pc.product_modification_codes = []
        if config.get("crust_mod_code"): pc.product_modification_codes.append(config["crust_mod_code"])
        if config.get("crust_flavor_code"): pc.product_modification_codes.append(config["crust_flavor_code"])

        # Check for next pizza
        next_index = pizza_index + 1
        if next_index < len(self.pizza_configs):
            self.current_pizza_index = next_index
            return f"✅ Pizza #{pizza_index + 1} saved!\n\n" + self.get_pizza_options(next_index)
        else:
            self.current_pizza_index = pizza_index
            return (
                f"✅ Pizza #{pizza_index + 1} saved!\n\n"
                f"All {len(self.pizza_configs)} pizza(s) are configured.\n"
                f"Type '**Add to Cart**' or '**Confirm**' to see the final price."
            )

    # ══════════════════════════════════════
    # Phase 5: Cart
    # ══════════════════════════════════════

    def add_to_cart(self) -> str:
        """Executes the add-to-cart action and returns total price or error."""
        if not self.current_deal_id or not self.pizza_configs:
            return "⚠️ Please complete your pizza configuration before adding to cart."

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
                return (
                    f"🎉 **Added to Cart Successfully!**\n\n"
                    f"💰 **Current Cart Total: ${total:.2f}**\n\n"
                    f"---\n"
                    f"If the price looks good, type '**Generate Payment Link**' or '**PayPal**' to finish.\n"
                    f"Need changes? Just let me know which pizza to adjust."
                )
            return "❌ Failed to add to cart. No data returned from server."
        except Exception as e:
            err = str(e)
            return (
                f"❌ **Failed to Add to Cart**\n\n"
                f"Error: `{err}`\n\n"
                f"Common reasons:\n"
                f"- Configuration does not meet deal requirements (min pizzas, topping limits)\n"
                f"- Deal is no longer available at this store\n\n"
                f"Please tell me how you'd like to adjust the order."
            )

    # ══════════════════════════════════════
    # Phase 6: Payment
    # ══════════════════════════════════════

    def get_payment_link(self) -> str:
        """Generates a PayPal payment link."""
        try:
            url = self.client.checkout.get_paypal_link()
            if url:
                return (
                    f"✅ **PayPal Link Generated!**\n\n"
                    f"🔗 {url}\n\n"
                    f"Click the link to finish payment. Your order will be confirmed automatically after payment."
                )
            return "❌ Failed to generate payment link. Token may have expired. Please log in again."
        except Exception as e:
            return f"❌ Error generating payment link: {str(e)}"

    # ══════════════════════════════════════
    # Helpers
    # ══════════════════════════════════════

    def _build_topping_map(self) -> Dict[int, str]:
        tm = {}
        if not self.deal_context or not self.deal_context.toppings: return tm
        t = self.deal_context.toppings
        for top in t.cheese_toppings: tm[top.topping_id] = top.title
        for cat_list in t.non_cheese_toppings.values():
            for top in cat_list: tm[top.topping_id] = top.title
        return tm

    def get_order_summary(self) -> str:
        """Returns a summary of the current configuration for confirmation."""
        if not self.pizza_configs: return "Cart is empty."
        topping_map = self._build_topping_map()
        sauce_map = {s.id: s.title for s in self.deal_context.sauces} if self.deal_context else {}
        
        lines = ["📋 **Your Order Summary**\n"]
        for i, pc in enumerate(self.pizza_configs, 1):
            topping_names = [topping_map.get(tid, str(tid)) for tid in pc.toppings]
            mod_str = f" + {', '.join(pc.product_modification_codes)}" if pc.product_modification_codes else ""
            sauce_name = sauce_map.get(pc.sauce_id, str(pc.sauce_id)) if pc.sauce_id else "Not selected"
            lines.append(f"  **🍕 Pizza #{i}** (SKU: {pc.sku}{mod_str})")
            lines.append(f"     Toppings: {', '.join(topping_names) or 'Signature'}")
            lines.append(f"     Sauce: {sauce_name}")
            lines.append("")
        return "\n".join(lines)
