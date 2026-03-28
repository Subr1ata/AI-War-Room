# Competitive Intelligence War Room

An autonomous, human-in-the-loop corporate espionage and strategy engine built for the DEV Community Notion MCP Challenge. 

## The Concept (Empire Building)
The challenge prompt asked us to "scale side hustles or empires." While others built internal to-do lists, this project is an **offensive empire-building tool**. It autonomously scrapes the live internet via DuckDuckGo, uses Google Gemini to identify competitor threats, and pipelines them into Notion. It waits for human approval, then autonomously generates 500-word strategic counter-measures.

## 🏗️ The Architecture (Enterprise-Grade)
This project strictly adheres to **Clean Architecture**, **Hexagonal Ports and Adapters**, and **Domain-Driven Design (DDD)**. 
- **Domain Layer:** Pure Python entities (`IntelBrief`, `StrategyReport`). They enforce their own invariants via `__post_init__`. Invalid states literally cannot exist in this application.
- **Application Layer:** Isolated Use Cases orchestrate the workflow.
- **Infrastructure Layer:** Hexagonal Adapters for Notion, Gemini 2.5 Flash, and DuckDuckGo Search. The FastMCP server is completely agnostic to the underlying integrations.

---

## ⚙️ Setup & Configuration

You do not need to read the code to run this. Follow these exact steps.

### 1. Notion Database Setup
You must create two specific databases in your Notion workspace and share them with your Notion Integration (Connection).

**Database 1: "Idea Inbox"**
Create a database with these properties:
*   `Name` (Type: Title)
*   `Summary` (Type: Text)
*   `Status` (Type: Select) -> Options: `Pending`, `Approved`, `Processed`.

**Database 2: "Content Calendar"**
Create a database with this property:
*   `Article Title` (Type: Title)

### 2. Environment Variables
Create a `.env` file in the root directory and add your keys. Extract the Database IDs from your Notion URLs.
```env
GEMINI_API_KEY="your_google_gemini_key"
NOTION_TOKEN="your_notion_integration_secret"
NOTION_IDEA_DB_ID="id_of_intel_inbox_db"
NOTION_CONTENT_DB_ID="id_of_strategy_war_room_db"
```

### 3. Installation
Require Python 3.10+.
```bash
python -m venv venv
source venv/bin/activate
# On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Optional: Colored Logging & Timestamps
By default, terminal output uses colors and no timestamps for cleaner display. To customize:

```bash
# Show timestamps in terminal output
export SHOW_TIMESTAMPS=true
python scheduler.py

# Or disable colors (if your terminal doesn't support them)
export NO_COLOR=true
python scheduler.py
```

**WCAG-Compliant Output:**
The system follows WCAG (Web Content Accessibility Guidelines) with a formal icon system:

- 🟢 **Green** (++): Action or event log
- 🔵 **Blue** (!!): Ongoing action or process  
- 🔵 **Cyan** (..): Completed action that was ongoing
- � **Magenta** (>>): Calculated output or result
- ⚪ **White** ({variable}): Variable or value dumps
- 🔴 **Red** ($$): Error or failure
- � **Yellow** (??): Warning or attention needed

**Formal Icon System:**
- `++` - Action or event log (green)
- `!!` - Ongoing action or process (blue)
- `..` - Completed action that was ongoing (cyan)
- `>>` - Calculated output or result (magenta)
- `{variable}` - Variable or value dumps (white) - proper syntax below
- `$$` - Error or failure (red)
- `??` - Warning or attention needed (yellow)

**Variable Syntax:**
- `{variable}: value` - Configuration settings and string values
- `{variable} ( count )` - Counts (clear that it's a number)
- `{variable} [ item1, item2 ]` - Actual lists with multiple items
- `{boolean}: yes/no` - Boolean flags only

**Sample Clean Output:**
```
++ Scheduler started
{cached items} (3)
++ Configuration loaded
{multi-threaded}: yes
{brief generation}: hourly
{approval checks}: every minute
!! Brief generation started
{industries} (10)
{cached industry} [electric vehicles]
!! Processing electric vehicles
!! Approval check started
.. Approval check completed
>> Next approval check: 1 minute
{rate limiting}: yes
$$ Brief generation failed
$$ Network error: ConnectError...
$$ API limit: 429 RESOURCE_EXHAUSTED
```

**WCAG Compliance:**
- ✅ **Unambiguous**: Each variable name clearly indicates its purpose
- ✅ **Consistent**: Counts use `(count)`, lists use `[item]`, booleans use `yes/no`
- ✅ **Clear semantics**: `{multi-threaded}: yes` instead of confusing `{mode}: multi-threaded`
- ✅ **Descriptive**: `{brief generation}` and `{approval checks}` instead of generic `{interval}`

**Key Features:**
- ✅ **Formal icon system**: Consistent visual language for different message types
- ✅ **Clear language**: Simple, concise messages
- ✅ **Fast reading**: No verbose technical details
- ✅ **High contrast**: Color-coded for accessibility
- ✅ **Reduced noise**: Filters out HTTP requests and technical logs
- ✅ **Professional appearance**: Suitable for production environments

---

## 🚀 How to Run and Use the System

There are two ways to operate the War Room.

### Method A: Windsurf / Claude Desktop (MCP Mode)
This exposes the system as native tools to your AI IDE or Claude Desktop.
1. Add the MCP server to your `mcp_config.json` (as shown in `.codeium/windsurf/mcp_config.json.example`).
2. Point it to the absolute path of your `venv/bin/python` and `main.py`.
3. Open your AI chat and say: *"Generate intel briefs for the 'electric vehicles' industry and save them to Notion."*
4. Go to Notion, change a status to `Approved`.
5. Tell the AI: *"Process all approved briefs and write strategy reports."*

### Method B: Autonomous Background Scheduler
If you want the system to run in the background without an IDE:
1. Edit `industries.txt` to include the markets you want to track.
2. Configure frequencies and advanced features in `config.json`:
   - **Brief Generation**: Runs every 60 minutes (configurable)
   - **Approved Brief Processing**: Runs every 60 seconds (configurable)
   - **Rate Limiting**: Prevents API abuse with configurable limits
   - **Caching**: Reduces API calls by caching recent briefs
   - **Backup**: Automatic backups of data and configuration
3. Run the scheduler:
```bash
python scheduler.py
```
4. The system uses **multi-threaded architecture** with separate threads for:
   - Brief generation (hourly, with caching and rate limiting)
   - Approved brief processing (per-minute, with concurrent limits)
   - Automatic backups (configurable intervals)
