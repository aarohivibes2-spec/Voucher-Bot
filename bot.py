import os
import io
import random
import asyncio
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import qrcode
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ================= CONFIGURATION =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9236129256:AAFPGzxNlZIhA-2zLgh-tCxi687smn86Tqc")
UPI_ID = os.environ.get("UPI_ID", "Paytm.s2b9rko@pty")
UPI_NAME = "Voucher Store"
ADMIN_USERNAME = "LYIHU3"
ADMIN_ID = 9263443424
BOT_USERNAME = "@Vouchers_hubbot"

# Channel jahan verify aur auto-post dono honge
PROOF_CHANNEL_ID = "@Giftvoucherhub"

CHANNELS = [
    ("🔵 Join Voucher Hub", "https://t.me/Giftvoucherhub", PROOF_CHANNEL_ID),
]

# Har voucher ki alag details (value, server, price)
VOUCHERS = {
    "amz_800": {"btn": "🟠 Amazon 800 - ₹499", "name": "Amazon 800", "value": "800", "server": "Server 1", "stock": 10, "tiers": {1: 499, 2: 489, 5: 479, 10: 459}},
    "amz_500": {"btn": "🟡 Amazon 500 - ₹249", "name": "Amazon 500", "value": "500", "server": "Server 1", "stock": 10, "tiers": {1: 249, 2: 239, 5: 229, 10: 209}},
    "flp_800": {"btn": "🔵 Flipkart 800 - ₹499", "name": "Flipkart 800", "value": "800", "server": "Server 2", "stock": 10, "tiers": {1: 499, 2: 489, 5: 479, 10: 459}},
    "mmt_10k": {"btn": "🔴 MakeMyTrip 10k - ₹1999", "name": "MakeMyTrip 10000", "value": "10000", "server": "Server 3", "stock": 5, "tiers": {1: 1999, 2: 1949, 5: 1899, 10: 1799}},
    "blk_1200": {"btn": "🟡 BlinkIt 1200 - ₹599", "name": "BlinkIt 1200", "value": "1200", "server": "Server 2", "stock": 8, "tiers": {1: 599, 2: 589, 5: 569, 10: 549}},
    "play_800": {"btn": "🟢 PlayStore 800 - ₹499", "name": "PlayStore 800", "value": "800", "server": "Server 1", "stock": 12, "tiers": {1: 499, 2: 489, 5: 479, 10: 459}},
    "zom_800": {"btn": "🔴 Zomato 800 - ₹349", "name": "Zomato 800", "value": "800", "server": "Server 4", "stock": 10, "tiers": {1: 349, 2: 339, 5: 329, 10: 309}},
    "swg_849": {"btn": "🟠 Swiggy 849 - ₹349", "name": "Swiggy 849", "value": "849", "server": "Server 4", "stock": 10, "tiers": {1: 349, 2: 339, 5: 329, 10: 309}},
    "dom_849": {"btn": "🔵 Dominos 849 - ₹349", "name": "Dominos 849", "value": "849", "server": "Server 4", "stock": 10, "tiers": {1: 349, 2: 339, 5: 329, 10: 309}},
}

USER_WALLETS = {}
USER_ORDERS = {}
PENDING_ORDERS = {}
ORDER_COUNTER = 70   # Order ID -000071 se start hogi
SAVED_QR_FILE_ID = None
AUTO_POST_ENABLED = True  # Auto-posting on/off toggle ke liye

# ================= RENDER KEEP-ALIVE SERVER =================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7!")

def start_web_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

# ================= AUTO CHANNEL POSTER (4-5 PER HOUR) =================
async def auto_channel_poster(app: Application):
    global ORDER_COUNTER
    await asyncio.sleep(10)  # Bot start hone ke 10 sec baad shuru hoga
    while True:
        try:
            if AUTO_POST_ENABLED:
                ORDER_COUNTER += 1
                order_id = f"-{ORDER_COUNTER:06d}"

                # Random voucher select karein
                v_key = random.choice(list(VOUCHERS.keys()))
                voucher = VOUCHERS[v_key]

                # Kabhi 1 aur kabhi 2 quantity ka realistic variation
                qty = random.choices([1, 2], weights=[85, 15])[0]
                unit_price = get_unit_price(voucher["tiers"], qty)
                total_price = int(unit_price * qty)
                total_value = int(voucher["value"]) * qty

                # Realistic random 6-digit prefix + xxx (e.g., 745465xxx)
                random_uid = f"{random.randint(500000, 999999)}xxx"

                channel_post = (
                    f"🧪 PURCHASE SUCCESS\n\n"
                    f"📅 New Purchase Success\n\n"
                    f"{voucher['name']}\n"
                    f"Amount: {total_value}\n"
                    f"Price: ₹{total_price}\n"
                    f"Server: {voucher['server']}\n"
                    f"Order ID: {order_id}\n"
                    f"User ID: {random_uid}\n\n"
                    f"Thanks for Checking ❤️\n"
                    f"{BOT_USERNAME}"
                )

                await app.bot.send_message(chat_id=PROOF_CHANNEL_ID, text=channel_post)
                print(f"Auto-posted order {order_id} to {PROOF_CHANNEL_ID}")

        except Exception as e:
            print(f"Auto-post error: {e}")

        # 660 sec (11 min) se 960 sec (16 min) ke beech random delay -> har ghante ~4-5 posts
        delay = random.randint(660, 960)
        await asyncio.sleep(delay)

async def post_init(app: Application):
    asyncio.create_task(auto_channel_poster(app))

# ================= HELPER FUNCTIONS =================
def generate_upi_qr(amount: float, order_id: str) -> io.BytesIO:
    upi_link = f"upi://pay?pa={UPI_ID}&pn={UPI_NAME}&am={amount:.2f}&tn=Order_{order_id}&cu=INR"
    qr = qrcode.make(upi_link)
    bio = io.BytesIO()
    bio.name = "qr.png"
    qr.save(bio, "PNG")
    bio.seek(0)
    return bio

def mask_user_id(user_id: int) -> str:
    uid_str = str(user_id)
    if len(uid_str) > 3:
        return uid_str[:-3] + "xxx"
    return uid_str + "xxx"

def main_menu_keyboard():
    keyboard = [
        ["🟢 Buy Vouchers 🏷️", "🟣 History 📜"],
        ["🟡 Disclaimer ⚠️", "🔵 Support ☎️"],
        ["🟠 💰 Balance", "🔴 🏠 Main Menu"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def force_join_keyboard():
    buttons = [[InlineKeyboardButton(name, url=url)] for name, url, _ in CHANNELS]
    buttons.append([InlineKeyboardButton("🟢 ✅ Verify Channel", callback_data="verify_join")])
    return InlineKeyboardMarkup(buttons)

async def is_user_joined(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    for _, _, chat_id in CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            if member.status in ["left", "kicked"]:
                return False
        except Exception:
            continue
    return True

def get_unit_price(tiers: dict, qty: int) -> float:
    applicable_price = tiers[1]
    for tier_qty, price in sorted(tiers.items()):
        if qty >= tier_qty:
            applicable_price = price
    return float(applicable_price)

def voucher_list_keyboard():
    buttons, row = [], []
    for key, data in VOUCHERS.items():
        row.append(InlineKeyboardButton(data["btn"], callback_data=f"v|{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("🔴 🔙 Back to Main Menu", callback_data="main_menu")])
    return InlineKeyboardMarkup(buttons)

# ================= HANDLERS =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"👋 Hello {user.first_name}!\n\nBot use karne ke liye niche diya gaya channel join karein:",
        reply_markup=force_join_keyboard(),
    )

async def toggle_autopost(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global AUTO_POST_ENABLED
    if update.effective_user.id != ADMIN_ID:
        return
    AUTO_POST_ENABLED = not AUTO_POST_ENABLED
    status = "ON 🟢" if AUTO_POST_ENABLED else "OFF 🔴"
    await update.message.reply_text(f"⚙️ Auto Channel Poster ab **{status}** hai!", parse_mode="Markdown")

async def send_welcome_menu(message):
    await message.reply_text(
        "✨ Welcome to Cheap Gift Code and Voucher Bot ✨\n\nNiche diye gaye buttons se navigate karein 👇",
        reply_markup=main_menu_keyboard(),
    )

async def save_qr_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global SAVED_QR_FILE_ID
    SAVED_QR_FILE_ID = update.message.photo[-1].file_id
    await update.message.reply_text("✅ **Custom QR Photo Set Ho Gayi Hai!**", parse_mode="Markdown")

async def handle_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "verify_join":
        if await is_user_joined(user_id, context):
            await send_welcome_menu(query.message)
        else:
            await query.answer("❌ Kripya pehle channel join karein!", show_alert=True)

    elif data == "main_menu":
        context.user_data.clear()
        await send_welcome_menu(query.message)

    elif data == "back_to_vouchers":
        context.user_data.clear()
        text = "⚠️ Note: Video proof is mandatory for any support or claims.\n\n⚡ Select your voucher below:"
        if query.message.photo:
            await query.message.delete()
            await query.message.chat.send_message(text, reply_markup=voucher_list_keyboard())
        else:
            await query.edit_message_text(text, reply_markup=voucher_list_keyboard())

    elif data.startswith("v|"):
        v_key = data.split("|")[1]
        voucher = VOUCHERS.get(v_key)
        if not voucher:
            return
        tiers = voucher["tiers"]
        text = (
            f"🎁 {voucher['name']} (Value: ₹{voucher['value']})\n"
            f"🖥️ Server: {voucher['server']}\n"
            f"📦 Available stock: {voucher['stock']} codes\n\n"
            f"Available Packages (per-code):\n"
            f"• 1 Code -> ₹{tiers[1]:.2f} / code\n"
            f"• 2 Codes -> ₹{tiers[2]:.2f} / code\n"
            f"• 5 Codes -> ₹{tiers[5]:.2f} / code\n"
            f"• 10 Codes -> ₹{tiers[10]:.2f} / code\n\n"
            f"Select quantity 👇"
        )
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🟢 1 CODE*", callback_data=f"qty|{v_key}|1"),
                InlineKeyboardButton("🔵 5 CODES*", callback_data=f"qty|{v_key}|5"),
            ],
            [InlineKeyboardButton("🟡 ✏️ Custom Quantity", callback_data=f"custom|{v_key}")],
            [
                InlineKeyboardButton("🟠 🔙 Back", callback_data="back_to_vouchers"),
                InlineKeyboardButton("🔴 🏠 Main Menu", callback_data="main_menu"),
            ],
        ])
        if query.message.photo:
            await query.message.delete()
            await query.message.chat.send_message(text, reply_markup=keyboard)
        else:
            await query.edit_message_text(text, reply_markup=keyboard)

    elif data.startswith("custom|"):
        v_key = data.split("|")[1]
        context.user_data["awaiting_custom_qty"] = v_key
        await query.message.reply_text("🔢 Kitne codes chahiye? Number type karke bhejein (e.g. 2, 3, 10):")

    elif data.startswith("qty|"):
        _, v_key, qty_str = data.split("|")
        await send_payment_qr(query.message, context, v_key, int(qty_str), delete_prev=True)

    elif data.startswith("paid|"):
        order_id = data.split("|")[1]
        context.user_data["awaiting_utr"] = order_id
        await query.message.reply_text("📲 Please send your 12-digit UTR Number:")

    elif data.startswith("approve|"):
        if user_id != ADMIN_ID:
            return
        order_id = data.split("|")[1]
        order = PENDING_ORDERS.get(order_id)
        if not order:
            await query.edit_message_text("⚠️ Order already processed or not found.")
            return

        order["status"] = "Success ✅"
        masked_uid = mask_user_id(order["user_id"])

        channel_post = (
            f"🧪 PURCHASE SUCCESS\n\n"
            f"📅 New Purchase Success\n\n"
            f"{order['voucher_name']}\n"
            f"Amount: {order['total_value']}\n"
            f"Price: ₹{int(order['total'])}\n"
            f"Server: {order['server']}\n"
            f"Order ID: {order['order_id']}\n"
            f"User ID: {masked_uid}\n\n"
            f"Thanks for Checking ❤️\n"
            f"{BOT_USERNAME}"
        )

        try:
            await context.bot.send_message(chat_id=PROOF_CHANNEL_ID, text=channel_post)
            await query.edit_message_text(f"✅ **Approved & Published to Channel!**\n\nOrder ID: `{order_id}`", parse_mode="Markdown")
            await context.bot.send_message(
                chat_id=order["user_id"],
                text=f"🎉 **Payment Verified!**\nOrder ID: `{order_id}` ({order['voucher_name']})\nAapka voucher jaldi hi bhej diya jayega!",
                parse_mode="Markdown"
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Channel mein post nahi ho paya. Bot ko channel mein Admin banayein!\nError: {e}")

    elif data.startswith("reject|"):
        if user_id != ADMIN_ID:
            return
        order_id = data.split("|")[1]
        order = PENDING_ORDERS.get(order_id)
        if order:
            order["status"] = "Rejected ❌"
            await query.edit_message_text(f"❌ **Order Rejected:** `{order_id}`", parse_mode="Markdown")
            try:
                await context.bot.send_message(
                    chat_id=order["user_id"],
                    text=f"❌ Order `{order_id}` ka payment verify nahi ho paya. Support se sampark karein.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass

async def send_payment_qr(message, context, v_key: str, qty: int, delete_prev: bool = False):
    global ORDER_COUNTER
    ORDER_COUNTER += 1
    order_id = f"-{ORDER_COUNTER:06d}"

    voucher = VOUCHERS[v_key]
    unit_price = get_unit_price(voucher["tiers"], qty)
    total = unit_price * qty
    total_value = int(voucher["value"]) * qty

    context.user_data["current_order"] = {
        "order_id": order_id,
        "voucher_name": voucher["name"],
        "total_value": total_value,
        "server": voucher["server"],
        "qty": qty,
        "total": total,
    }

    caption = (
        f"💳 Payment for {voucher['name']}\n\n"
        f"📌 Order ID: {order_id}\n"
        f"🎁 Voucher: {voucher['name']} (Value: ₹{total_value})\n"
        f"🖥️ Server: {voucher['server']}\n"
        f"🔢 Qty: {qty}\n"
        f"💰 Per Code: ₹{unit_price:.2f}\n"
        f"💵 Total: ₹{total:.2f}\n\n"
        f"⏳ QR valid for 10 minutes\n"
        f"👉 Scan & pay then tap 'I've paid' below."
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 ✅ I've paid", callback_data=f"paid|{order_id}")],
        [
            InlineKeyboardButton("🟠 🔙 Back", callback_data=f"v|{v_key}"),
            InlineKeyboardButton("🔴 🏠 Main Menu", callback_data="main_menu"),
        ],
    ])

    if delete_prev:
        try:
            await message.delete()
        except Exception:
            pass

    qr_photo = SAVED_QR_FILE_ID if SAVED_QR_FILE_ID else generate_upi_qr(total, order_id)
    await message.chat.send_photo(photo=qr_photo, caption=caption, reply_markup=keyboard)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user_id = update.effective_user.id

    if text == "🟢 Buy Vouchers 🏷️":
        context.user_data.clear()
        await update.message.reply_text(
            "⚠️ Note: Uncut screen recording is mandatory for any support or claims.\n\n⚡ Select your voucher below:",
            reply_markup=voucher_list_keyboard(),
        )
        return

    elif text == "🟣 History 📜":
        orders = USER_ORDERS.get(user_id, [])
        if not orders:
            await update.message.reply_text("📦 NO Orders Yet !!\n\nRecently placed orders will be shown here !!")
        else:
            lines = ["📜 **Your Recent Orders:**\n"]
            for o in orders[-5:]:
                lines.append(f"• `{o['order_id']}` - {o['voucher_name']} (x{o['qty']}) - ₹{o['total']:.2f} [{o['status']}]")
            await update.message.reply_text("\n".join(lines), parse_mode="Markdown")
        return

    elif text == "🟡 Disclaimer ⚠️":
        await update.message.reply_text(
            "⚠️ Disclaimer\n\n• No Refund / Replacement Allowed\n• Contact Support for problems\n• No returns after purchasing\n• Prices are fixed !!"
        )
        return

    elif text == "🔵 Support ☎️":
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"🔵 💬 Message @{ADMIN_USERNAME}", url=f"https://t.me/{ADMIN_USERNAME}")]])
        await update.message.reply_text(f"📞 Contact @{ADMIN_USERNAME} for support\nUser ID: {user_id}", reply_markup=kb)
        return

    elif text == "🟠 💰 Balance":
        bal = USER_WALLETS.get(user_id, 0.0)
        await update.message.reply_text(f"💼 Your Wallet Balance: ₹{bal:.2f}")
        return

    elif text == "🔴 🏠 Main Menu":
        context.user_data.clear()
        await send_welcome_menu(update.message)
        return

    if "awaiting_custom_qty" in context.user_data:
        v_key = context.user_data.pop("awaiting_custom_qty")
        if text.isdigit() and 1 <= int(text) <= VOUCHERS[v_key]["stock"]:
            await send_payment_qr(update.message, context, v_key, int(text))
        else:
            await update.message.reply_text("❌ Invalid quantity! Stock ke andar valid number dalein.")
        return

    if "awaiting_utr" in context.user_data:
        if text.isdigit() and len(text) == 12:
            order_id = context.user_data.pop("awaiting_utr")
            order_info = context.user_data.get("current_order", {})
            order_info["utr"] = text
            order_info["status"] = "Pending Verification"
            order_info["user_id"] = user_id

            USER_ORDERS.setdefault(user_id, []).append(order_info)
            PENDING_ORDERS[order_id] = order_info

            await update.message.reply_text(
                f"✅ UTR `{text}` receive ho gaya hai!\n📌 Order ID: `{order_id}`\n\nPayment verify hote hi gift code bhej diya jayega.",
                parse_mode="Markdown",
            )
            try:
                msg = (
                    f"🔔 **New Order Verification!**\n\n"
                    f"👤 User: `{user_id}`\n"
                    f"📌 Order ID: `{order_id}`\n"
                    f"🎁 Item: {order_info.get('voucher_name')}\n"
                    f"💰 Value: {order_info.get('total_value')}\n"
                    f"🖥️ Server: {order_info.get('server')}\n"
                    f"🔢 Qty: {order_info.get('qty')}\n"
                    f"💵 Paid: ₹{int(order_info.get('total', 0))}\n"
                    f"🏦 UTR: `{text}`"
                )
                admin_kb = InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("🟢 ✅ Approve & Post", callback_data=f"approve|{order_id}"),
                        InlineKeyboardButton("🔴 ❌ Reject", callback_data=f"reject|{order_id}"),
                    ]
                ])
                await context.bot.send_message(chat_id=ADMIN_ID, text=msg, reply_markup=admin_kb, parse_mode="Markdown")
            except Exception:
                pass
        else:
            await update.message.reply_text("❌ Kripya valid 12-digit numeric UTR number bhejein:")
        return

def main():
    threading.Thread(target=start_web_server, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("autopost", toggle_autopost))
    app.add_handler(MessageHandler(filters.PHOTO, save_qr_photo))
    app.add_handler(CallbackQueryHandler(handle_callbacks))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
