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


# No module-level hardcoded constants — all data is derived from API responses at runtime.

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
        self.product_configuration_id: int = 0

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
            "productConfigurationId": self.product_configuration_id,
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
    # Phase 0: Authentication
    # ══════════════════════════════════════

    def _is_authenticated(self) -> bool:
        """Returns True if the session contains a valid customer token."""
        return bool(
            self.client.session_data.get("customerToken")
            or self.client.session_data.get("customer_token")
            or self.client.session_data.get("accessToken")
        )

    def login(self, cookie_str: str) -> str:
        """
        Authenticates using a raw browser cookie string.
        The user should copy all cookies from papajohns.com in their browser's DevTools,
        paste the raw cookie string here, and the SDK will import the session.
        """
        try:
            result = self.client.login(cookie_str)
            if result and result.success:
                email = self.client.session_data.get("email", "")
                name  = self.client.session_data.get("firstName", "")
                ident = name or email or "Guest"
                return (
                    f"✅ **Logged in successfully as {ident}!**\n\n"
                    f"Your session has been saved. You can now place orders.\n"
                    f"Type anything to continue to store selection."
                )
            return "❌ Login failed. Please check the cookie string and try again."
        except Exception as e:
            return f"❌ Login error: {str(e)}"

    # ══════════════════════════════════════
    # Phase 1: Store
    # ══════════════════════════════════════

    def get_or_confirm_store(self) -> str:
        """Entry point. Checks auth first, then confirms the store."""
        # 1. Check authentication
        if not self._is_authenticated():
            return (
                "👋 **Welcome to Papa John's!**\n\n"
                "To place an order, I need your account session.\n"
                "Please paste your browser cookie string from papajohns.com:\n\n"
                "_(How to get it: Open papajohns.com → F12 DevTools → "
                "Application → Cookies → copy all as header string)_"
            )

        # 2. Check stored store
        sid = self.client.session_data.get("store_id")
        if not sid:
            return (
                "🏪 Session confirmed! Now let's find your store.\n"
                "Please provide your ZIP Code."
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
        
        lines = [f"📍 Found the following stores near **{zip_code}**.\n"]
        for i, s in enumerate(stores, 1):
            addr = f"{s.address.address1}, {s.address.city}" if s.address else "Unknown address"
            lines.append(f"  {i}. **#{s.store_id}** — {addr}")
        
        lines.append("\n**请告诉我您选择哪家店，以及是自取 (Carryout) 还是派送 (Delivery)？**")
        lines.append("默认：**自取 (Carryout)**")
        return "\n".join(lines)

    def set_store(self, store_id: int, order_type: str = "CARRYOUT") -> str:
        """Confirms and switches to the specified store and sets order type."""
        store = self.client.store.get_details(store_id)
        if not store:
            return f"❌ Store ID **#{store_id}** not found. Please try again."
        
        self.current_store_id = store_id
        self.client.session_data["store_id"] = store_id
        
        # Automatically set order type (default Carryout)
        auth_msg = self.set_order_type(order_type)
        
        addr = f"{store.address.address1}, {store.address.city}" if store.address else ""
        return (
            f"✅ Switched to store **#{store_id}** — {addr}\n"
            f"{auth_msg}\n\n"
            f"Loading today's deals for you..."
        )

    # ══════════════════════════════════════
    # Phase 2: Deals
    # ══════════════════════════════════════

    def set_order_type(self, order_type: str) -> str:
        """Switch between CARRYOUT and DELIVERY. Must be called before adding to cart."""
        normalized = order_type.strip().upper()
        if normalized not in ("CARRYOUT", "DELIVERY"):
            return f"❌ Invalid order type '{order_type}'. Must be CARRYOUT or DELIVERY."
        self.client.session_data["order_type"] = normalized
        self.client.cart.empty()  # Reset cart so the new order type takes effect
        label = "自取 (Carryout)" if normalized == "CARRYOUT" else "外送 (Delivery)"
        return f"✅ Order type switched to **{label}**. Cart has been reset."

    def get_all_deals(self, hint: str = "") -> str:
        """Lists all deals for the current store with full name, price and description."""
        sid = self.current_store_id or self.client.session_data.get("store_id")
        if not sid:
            return "⚠️ Please confirm your store before viewing deals."

        deals = self.client.deals.get_by_store(int(sid))
        if not deals:
            return "😕 No deals available at this store currently."

        lines = ["🎉 **Available Deals at this Store** (Enter index or Deal ID to select):\n"]
        for i, d in enumerate(deals, 1):
            price_str = f"${d.display_price}" if d.display_price else "Price N/A"
            lines.append(f"  {i}. **[{d.deal_id}] {d.title}** — {price_str}")
            if d.description:
                lines.append(f"     _{d.description.strip()}_")
            lines.append("")  # blank line between deals for readability

        if hint:
            lines.append(f"💡 Based on your request '{hint}', I recommend looking at Pizza or Bundle deals.")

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
                # If there are multiple product groups, do NOT pre-select one.
                # Force the user to choose by setting to None.
                if len(step.product_group_ids) > 1:
                    self.pizza_configs.append(PizzaConfig(None, "", []))
                else:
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

        # 0. Signature Style Selection — show each style with its API-sourced ingredients
        if len(target_step.product_group_ids) > 1:
            topping_map = self._build_topping_map()
            sauce_map = {s.id: s.title for s in ctx.sauces}
            lines.append("**⓪ Choose your Pizza Style** (tell me the name or Style ID)\n")
            for pg_id in target_step.product_group_ids:
                pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == pg_id), None)
                if not pg:
                    continue
                mark = " ✅ (Current)" if cfg.product_group_id == pg_id else ""
                lines.append(f"   🍕 **{pg.title}**{mark} (Style ID: `{pg_id}`)")
                # Sauce
                if pg.default_sauce_id:
                    sauce_name = sauce_map.get(pg.default_sauce_id, f"Sauce #{pg.default_sauce_id}")
                    lines.append(f"      • Sauce: {self._bilingual(sauce_name)}")
                # Description from API
                if pg.description:
                    lines.append(f"      • {pg.description.strip()}")
                # Default toppings
                if pg.default_topping_ids:
                    names = [self._bilingual(topping_map.get(tid, f"#{tid}")) for tid in pg.default_topping_ids]
                    lines.append(f"      • Toppings: {', '.join(names)}")
                lines.append("")


        # 1. SIZE — from API: pg.available_sizes
        pg_id = cfg.product_group_id
        pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == pg_id), None)
        lines.append("**① Size**")
        if pg and pg.available_sizes:
            for sz in pg.available_sizes:
                size_label = f"{sz.name} ({sz.size})" if sz.size else sz.name
                lines.append(f"   ▸ {size_label} (Fixed for this deal)")
        else:
            lines.append("   ▸ (Size info not available)")
        lines.append("")

        # 2. CRUST — from API: pg.available_types + ctx.premium_crusts
        lines.append("**② Crust Type**")
        if pg and pg.available_types:
            lines.append("   Standard Options (Free):")
            for t in sorted(pg.available_types, key=lambda x: x.sort_order or 0):
                lines.append(f"   ▸ {self._bilingual(t.name)} (ID: {t.id})")
        # Premium crusts: filter keys that match the current size ID
        size_id = pg.default_size_id if pg else None
        if ctx.premium_crusts and size_id:
            paid = []
            for key, crusts in ctx.premium_crusts.items():
                if str(size_id) in key.split("-"):
                    paid.extend(crusts)
            if paid:
                lines.append("   Premium Options (Paid):")
                for cr in paid:
                    lines.append(f"   ▸ 💎 {self._bilingual(cr.name)} (+${cr.price:.2f}, Code: {cr.code})")
        lines.append("")

        # 3. CRUST FLAVOR — from API: ctx.crust_flavors
        lines.append("**③ Crust Flavor**")
        if ctx.crust_flavors and size_id:
            paid_flavors = []
            for key, flavors in ctx.crust_flavors.items():
                if str(size_id) in key.split("-"):
                    paid_flavors.extend(flavors)
            if paid_flavors:
                lines.append("   Flavor Upgrades (Paid):")
                for f in paid_flavors:
                    lines.append(f"   ▸ 💎 {self._bilingual(f.name)} (+${f.price:.2f}, Code: {f.code})")
            else:
                lines.append("   ▸ None (Not available at this store for this size)")
        else:
            lines.append("   ▸ None (Not available at this store)")
        lines.append("")

        # 4. INSTRUCTIONS (Bake, Cut, Sauce Portion, Cheese)
        # Rendered in sort order from API, using the group's own name field — no hardcoding
        emoji_seq = ["④", "⑤", "⑥", "⑦", "⑧", "⑨"]
        if pg and pg.available_instructions:
            for idx, grp in enumerate(pg.available_instructions):
                emoji = emoji_seq[idx] if idx < len(emoji_seq) else "▸"
                lines.append(f"**{emoji} {grp.name}**")
                if grp.description:
                    lines.append(f"   _{grp.description}_")
                for ins in sorted(grp.instructions, key=lambda x: x.sort_order or 0):
                    default_mark = " (Default)" if ins.id == grp.default_instruction_id else ""
                    lines.append(f"   ▸ {self._bilingual(ins.name)}{default_mark} (detail ID: {ins.id})")
                lines.append("")

        # 5. SAUCE — from API: ctx.sauces
        next_emoji_idx = len(pg.available_instructions) + 4 if (pg and pg.available_instructions) else 4
        sauce_emoji = emoji_seq[next_emoji_idx - 4] if (next_emoji_idx - 4) < len(emoji_seq) else "⑧"
        lines.append(f"**{sauce_emoji} Sauce Type**")
        for s in ctx.sauces:
            desc = f" — {s.description}" if s.description else ""
            lines.append(f"   ▸ {self._bilingual(s.title)} (ID: {s.id}){desc}")
        lines.append("")

        # 6. TOPPINGS — from API: ctx.toppings, grouped by category name from API (no keyword guessing)
        if ctx.toppings:
            if ctx.toppings.non_cheese_toppings:
                for cat_name, t_list in ctx.toppings.non_cheese_toppings.items():
                    lines.append(f"**🍖 {cat_name}**")
                    for t in t_list:
                        lines.append(f"   ▸ {self._bilingual(t.title)} (ID: {t.topping_id})")
                    lines.append("")
            if ctx.toppings.cheese_toppings:
                lines.append("**🧀 Extra Cheese**")
                for t in ctx.toppings.cheese_toppings:
                    lines.append(f"   ▸ {self._bilingual(t.title)} (ID: {t.topping_id})")
                lines.append("")

        lines.append("---")
        lines.append("📝 Tell me your choices (e.g., 'Thin Crust, Bacon & Mushroom, Well Done')")
        return "\n".join(lines)

    def describe_style(self, style_id: str) -> str:
        """Rigorous pizza style description based strictly on API-provided defaults."""
        if not self.deal_context:
            return "⚠️ Please select a deal first."
        
        ctx = self.deal_context
        pg = next((g for g in ctx.deal_config.product_groups if g.product_group_id == style_id), None)
        
        if not pg:
            return f"❌ Style ID '{style_id}' not found in this deal's configuration."

        topping_map = self._build_topping_map()
        sauce_map = {s.id: s.title for s in ctx.sauces}
        
        # 1. Elements of a Pizza
        title = pg.title or style_id.replace("-", " ").title()
        description = pg.description or ""
        
        # 2. Extract Sauce
        default_sauce = sauce_map.get(pg.default_sauce_id, "Standard Pizza Sauce")
        
        # 3. Extract Toppings
        default_toppings = []
        if pg.default_topping_ids:
            for tid in pg.default_topping_ids:
                default_toppings.append(topping_map.get(tid, f"Ingredient #{tid}"))
        
        # 4. Extract Crust Options
        crust_names = [t.name for t in pg.available_types] if pg.available_types else ["Original Crust"]
        
        lines = [
            f"🔍 **Style Profile: {title}**",
            f"_{description}_\n" if description else "",
            "**[Core Elements]**",
            f"• **Sauce**: {default_sauce}",
            f"• **Default Toppings**: {', '.join(default_toppings) if default_toppings else 'None (Plain Cheese)'}",
            f"• **Crust Options**: {', '.join(crust_names)}",
            f"• **Size**: {pg.available_sizes[0].name if pg.available_sizes else 'Large'}",
            "\n**[Customization]**",
            f"• **Max Toppings Allowed**: {pg.max_toppings}",
            "• **Instructions**: Bake and Cut are fully customizable.",
        ]
        
        return "\n".join(lines)

    def explain_option(self, option_name: str) -> str:
        """Explain an option by looking it up in the live API context (no hardcoded descriptions)."""
        if not self.deal_context:
            return "⚠️ Please select a deal first so I can look up option details."

        ctx = self.deal_context
        key = option_name.strip().lower()

        # Search in crust types (available_types)
        for pg in ctx.deal_config.product_groups:
            for t in (pg.available_types or []):
                if t.name and t.name.lower() == key:
                    return f"🔍 **{t.name}** (Crust Type, ID: {t.id}) — Available for this deal."

        # Search in instruction options (bake, cut, sauce portion, cheese)
        for pg in ctx.deal_config.product_groups:
            for grp in (pg.available_instructions or []):
                for ins in (grp.instructions or []):
                    if ins.name and ins.name.lower() == key:
                        tooltip = f" — {ins.tooltip_description}" if ins.tooltip_description else ""
                        default = " (Default)" if ins.id == grp.default_instruction_id else ""
                        return f"🔍 **{ins.name}**{default} ({grp.name}){tooltip}"

        # Search in premium crust upgrades
        for crusts in ctx.premium_crusts.values():
            for cr in crusts:
                if cr.name and cr.name.lower() == key:
                    return f"🔍 **{cr.name}** — Premium crust upgrade (+${cr.price:.2f}, Code: {cr.code})"

        # Search in crust flavors
        for flavors in ctx.crust_flavors.values():
            for f in flavors:
                if f.name and f.name.lower() == key:
                    return f"🔍 **{f.name}** — Crust flavor upgrade (+${f.price:.2f}, Code: {f.code})"

        # Search in sauces
        for s in ctx.sauces:
            if s.title and s.title.lower() == key:
                desc = f" — {s.description}" if s.description else ""
                return f"🔍 **{s.title}** (Sauce, ID: {s.id}){desc}"

        return f"🔍 '{option_name}': No matching option found in the current deal context. Please check the available options list."

    def configure_pizza(self, pizza_index: int, config: Dict[str, Any]) -> str:
        """Saves configuration for Pizza #N and returns the next step."""
        if pizza_index >= len(self.pizza_configs):
            return "❌ Pizza index out of range."

        pc = self.pizza_configs[pizza_index]

        # Force style selection if not yet set
        if pc.product_group_id is None and not (config.get("style") or config.get("product_group_id")):
            return "⚠️ Please select a pizza style (e.g., 'The Works') first."

        # Update Style/Product Group — accept 'style' or 'product_group_id'
        new_group = config.get("style") or config.get("product_group_id")
        if new_group and new_group != pc.product_group_id:
            pc.product_group_id = new_group
            pc.product_configuration_id = 0  # reset; will be resolved by server
            pc.sauce_id = None               # reset sauce so API default is re-applied below
            pc.toppings = []                 # reset toppings to new style's defaults

        if "product_configuration_id" in config:
            pc.product_configuration_id = config["product_configuration_id"]

        # Update SKU based on crust choice
        crust_type_id = config.get("crust_type_id", 1)
        if self.deal_context:
            pg = next((g for g in self.deal_context.deal_config.product_groups if g.product_group_id == pc.product_group_id), None)
            if pg and pg.product_skus:
                if isinstance(pg.product_skus, list):
                    matching = [s for s in pg.product_skus if f"-{crust_type_id}-" in s]
                    pc.sku = matching[0] if matching else pg.product_skus[0]
                elif isinstance(pg.product_skus, dict):
                    # Handle dict-style skus if they ever appear
                    sku_list = list(pg.product_skus.values())
                    matching = [s for s in sku_list if f"-{crust_type_id}-" in s]
                    pc.sku = matching[0] if matching else sku_list[0]

        # Sauce — default from API pg.default_sauce_id, not hardcoded
        if "sauce_id" in config:
            pc.sauce_id = config["sauce_id"]
        elif pc.sauce_id is None and self.deal_context:
            pg = next(
                (g for g in self.deal_context.deal_config.product_groups if g.product_group_id == pc.product_group_id),
                None
            )
            pc.sauce_id = pg.default_sauce_id if pg else None

        # Instructions — use groupId from API InstructionGroup.id, not hardcoded integers
        # Accept either a list of {groupId, detailId} dicts or legacy named keys for backward compat
        pc.instructions = []
        if "instructions" in config and isinstance(config["instructions"], list):
            # Preferred: pass [{"groupId": X, "detailId": Y}, ...] directly
            pc.instructions = config["instructions"]
        else:
            # Legacy named keys: resolve groupId from API data
            if self.deal_context:
                pg = next(
                    (g for g in self.deal_context.deal_config.product_groups if g.product_group_id == pc.product_group_id),
                    None
                )
                grp_name_to_id: Dict[str, int] = {
                    grp.name.upper(): grp.id
                    for grp in (pg.available_instructions or [])
                    if grp.name and grp.id is not None
                } if pg else {}

                legacy_map = {
                    "bake_detail_id": "BAKE",
                    "cut_detail_id": "CUT",
                    "sauce_portion_detail_id": "SAUCE PORTION",
                    "cheese_detail_id": "CHEESE",
                }
                for cfg_key, grp_name in legacy_map.items():
                    if config.get(cfg_key):
                        gid = grp_name_to_id.get(grp_name)
                        if gid is not None:
                            pc.instructions.append({"groupId": gid, "detailId": config[cfg_key]})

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
                # add_deal response already contains price via _handle_cart_response — no extra request needed
                p = self.client.cart_price

                lines = ["🎉 **Added to Cart Successfully!**\n"]
                if p:
                    lines.append("💰 **Price Breakdown (from API)**")
                    if p.total_before_discounts: lines.append(f"   • Original Price:   ${p.total_before_discounts:.2f}")
                    if p.total_savings:          lines.append(f"   • Deal Savings:    -${p.total_savings:.2f}")
                    if p.food_total:             lines.append(f"   • Food Subtotal:    ${p.food_total:.2f}")
                    if p.discount_total:         lines.append(f"   • Discount:        -${p.discount_total:.2f}")
                    for fee in (p.fee_list or []):
                        desc = fee.get("description", "Fee")
                        amt  = fee.get("amount", 0)
                        if amt: lines.append(f"   • {desc}: ${amt:.2f}")
                    if p.tax_total:              lines.append(f"   • Tax:              ${p.tax_total:.2f}")
                    if p.tip:                    lines.append(f"   • Tip:              ${p.tip:.2f}")
                    lines.append(f"\n   **Grand Total: ${p.grand_total:.2f}**")
                else:
                    lines.append(f"   **Grand Total: ${result.grand_total:.2f}**")

                lines.append("\n---")
                lines.append("If the price looks good, type '**Generate Payment Link**' or '**PayPal**' to finish.")
                lines.append("Need changes? Just let me know which pizza to adjust.")
                return "\n".join(lines)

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

    # UI-only translation table (English name → Chinese). Does NOT affect any API IDs or codes.
    _ZH: Dict[str, str] = {
        # Sauces
        "Original Pizza": "原味番茄酱",
        "BBQ": "BBQ 烟熏酱",
        "Alfredo Sauce": "阿尔弗雷多奶油酱",
        "Spinach Alfredo": "菠菜奶油酱",
        "Buffalo": "水牛城辣酱",
        "Ranch": "Ranch 沙拉酱",
        "Garlic": "大蒜酱",
        "Mushroom": "蘑菇酱",
        "Taco": "墨西哥塔可酱",
        "Donair": "多纳肉酱",
        "Mambo Sauce": "Mambo 甜辣酱",
        "Pizza Ranch": "披萨 Ranch 酱",
        "Roasted Garlic Truffle": "烤蒜松露酱",
        "Butter Chicken Sauce (Vegetarian)": "黄油鸡肉酱（素）",
        "Doritos® Cool Ranch® Sauce": "多力多滋酷 Ranch 酱",
        # Meats
        "Pepperoni": "意大利辣香肠",
        "Sausage": "意大利肉肠",
        "Spicy Italian Sausage": "意大利辣肉肠",
        "Bacon": "培根",
        "Canadian Bacon": "加拿大培根",
        "Beef": "牛肉",
        "Grilled Chicken": "烤鸡肉",
        "Philly Steak": "费城牛排",
        "Anchovies": "凤尾鱼",
        # Veggies
        "Pineapple": "菠萝",
        "Mushrooms": "蘑菇",
        "Black Olives": "黑橄榄",
        "Onions": "洋葱",
        "Green Peppers": "青椒",
        "Tomatoes": "番茄",
        "Fresh Spinach": "新鲜菠菜",
        "Jalapeño Peppers": "墨西哥辣椒",
        "Banana Peppers": "香蕉辣椒",
        # Cheese
        "Extra Cheese": "加量芝士",
        "3 Cheese Blend": "三色芝士混合",
        "Parmesan Romano": "帕玛森罗马诺芝士",
        # Crust Types
        "Original Crust": "原始饼底",
        "Thin Crust": "薄脆饼底",
        "New York Style Crust": "纽约式饼底",
        "Epic Stuffed Crust": "芝士卷边",
        "Garlic Epic Stuffed Crust": "大蒜芝士卷边",
        "Garlic Parmesan Cheese": "大蒜帕玛森风味边",
        # Bake
        "Normal Bake": "正常烤制",
        "Well Done": "烤老一点",
        # Cut
        "Normal Cut": "正常切法（8 份）",
        "Square Cut": "方块切",
        "Clean Cut": "整洁切",
        "No Cut": "不切",
        # Sauce Portion
        "Light": "少酱",
        "Normal": "正常酱量",
        "Extra": "多酱",
        "None": "不要酱",
        # Cheese amount
        "Normal Cheese": "正常芝士",
        "Light Cheese": "少芝士",
        "No Cheese": "不要芝士",
    }

    def _bilingual(self, english: str) -> str:
        """Returns 'English (中文)' if a translation exists, otherwise just English."""
        zh = self._ZH.get(english)
        return f"{english} ({zh})" if zh else english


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
