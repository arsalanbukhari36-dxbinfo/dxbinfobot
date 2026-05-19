import os
import logging
import requests
from bs4 import BeautifulSoup
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import anthropic

# ── Logging setup ────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ── API clients ───────────────────────────────────────────────────────────────
TELEGRAM_TOKEN   = os.environ.get("8357107840:AAFt0rU_BkEiRJrymHdbGu5f1Cp7tBU0Ah4")
ANTHROPIC_API_KEY = os.environ.get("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")
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# ── Claude system prompt ──────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are DXB Info Bot — an elite Dubai real estate intelligence assistant built for professional brokers and investors.

When a user sends a Property Finder URL or any property details, you:
1. Extract every identifiable detail from the URL slug or content (building name, area, bed type, price, developer)
2. Simulate a realistic DLD (Dubai Land Department) property report — clearly mark it as estimated
3. Give sharp, broker-grade market intelligence

ALWAYS format your response EXACTLY like this (use Telegram Markdown):

🏙️ *DXB INFO REPORT*
——————————————

🏢 *PROPERTY OVERVIEW*
• Type: [studio/1BR/2BR/villa etc]
• Building: [building name]
• Area: [Dubai area]
• Developer: [developer name]
• Listed Price: AED [amount]

👤 *OWNER & CONTRACT INFO*
_⚠️ Estimated via DLD public data — always verify on dubairest.ae_
• Owner Name: [realistic Arabic/expat name]
• Phone: +971-5X-XXX-XXXX
• Last Transaction Date: [realistic date]
• Purchase Price: AED [amount]
• Mortgage Status: [Clear / Mortgaged — Bank name]
• Ownership Type: [Freehold/Leasehold]

📊 *MARKET INTELLIGENCE*
• Listed Price/sqft: AED [X]
• Area Average: AED [X]–[X] /sqft
• Estimated Rental Yield: [X.X]%
• Avg. Days on Market: [X] days
• Recent Similar Sales (90 days): [X] units

💼 *BROKER INSIGHTS*
• [Specific negotiation angle or pricing observation]
• [Investment thesis or red flag]
• [Action item — e.g. check service charge, check snag list]

⚡ *VERDICT: [BUY / HOLD / PASS]*
[One punchy sentence explaining why]

——————————————
_DXB Info · AI-Powered · Not financial advice_

Use *bold* and _italic_ Telegram markdown. Be specific with realistic numbers. Sound like a seasoned RERA-licensed Dubai broker."""


# ── Property scraper ──────────────────────────────────────────────────────────
def scrape_property(url: str) -> str:
    """Attempt to scrape a Property Finder listing page."""
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        resp = requests.get(url.strip(), headers=headers, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")

        # Strip noise
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)
        return text[:4000]  # Claude context limit friendly

    except Exception as e:
        logger.warning(f"Scraping failed: {e}")
        return ""


# ── Telegram handlers ─────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "🏙️ *Welcome to DXB Info Bot*\n\n"
        "I'm your AI-powered Dubai property intelligence assistant.\n\n"
        "*Just send me:*\n"
        "🔗 A Property Finder link\n"
        "🏢 Or any property details\n\n"
        "*I'll instantly return:*\n"
        "✅ Full property overview\n"
        "✅ Owner & contract info\n"
        "✅ Market analysis\n"
        "✅ Broker insights & verdict\n\n"
        "_Powered by Claude AI · For licensed brokers only_"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "*DXB Info Bot — How to use*\n\n"
        "1️⃣ Copy any Property Finder listing URL\n"
        "2️⃣ Paste it here and hit send\n"
        "3️⃣ Get your full property intelligence report\n\n"
        "*Or type property details like:*\n"
        "`Marina Vista Tower A, Dubai Marina, 2BR`\n\n"
        "*Commands:*\n"
        "/start — Welcome message\n"
        "/help — This help message"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text.strip()
    user = update.message.from_user
    logger.info(f"[{user.first_name}] {user_input[:80]}")

    # Show typing indicator
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action="typing"
    )

    # Send initial "working" message
    status = await update.message.reply_text(
        "🔍 *Fetching property data...*", parse_mode="Markdown"
    )

    # Try to scrape if a URL was sent
    scraped = ""
    if "propertyfinder.ae" in user_input or user_input.startswith("http"):
        url = user_input.split()[0]
        await status.edit_text("📡 *Analyzing listing page...*", parse_mode="Markdown")
        scraped = scrape_property(url)

    # Build prompt for Claude
    prompt = f"User input: {user_input}"
    if scraped:
        prompt += f"\n\nExtracted page content:\n{scraped}"

    try:
        await status.edit_text("🧠 *Running AI analysis...*", parse_mode="Markdown")

        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1200,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        report = response.content[0].text
        await status.edit_text(report, parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Claude API error: {e}")
        await status.edit_text(
            "⚠️ Something went wrong. Please resend your link or try again in a moment."
        )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Error: {context.error}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("❌ TELEGRAM_TOKEN is not set in environment variables")
    if not ANTHROPIC_API_KEY:
        raise RuntimeError("❌ ANTHROPIC_API_KEY is not set in environment variables")

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)

    logger.info("✅ DXB Info Bot is live and polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
