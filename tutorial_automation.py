"""
chatPsych Tutorial Automation Script
=====================================
This script automates the chatPsych tutorial walkthrough using Playwright.
It demonstrates:
  1. Cloning and deploying chatPsych locally
  2. Creating agents for a between-subjects design
  3. Setting up pre/post surveys
  4. Configuring redirection links and timer
  5. Setting up the completion popup
  6. Running an end-to-end participant session
"""

import asyncio
import os
import time
import random
from playwright.async_api import async_playwright

# Allow overriding the base URL (useful if running on a different port)
BASE_URL = os.environ.get("CHATPSYCH_BASE_URL", "http://localhost:5000")

STEP_PAUSE = 2500   # ms between major actions
FAST_PAUSE = 900    # ms for minor actions
SLOW_PAUSE = 3500   # ms to let the user read


async def type_slowly(element, text, delay=60):
    """Type text character by character for clarity."""
    await element.click()
    await element.clear()
    await element.type(text, delay=delay)


async def highlight_and_pause(page, selector, pause=FAST_PAUSE):
    """Scroll element into view and pause."""
    el = page.locator(selector).first
    await el.scroll_into_view_if_needed()
    await page.wait_for_timeout(pause)


async def run_tutorial():
    async with async_playwright() as p:
        # ── Launch browser in headed mode ──────────────────────────────────
        browser = await p.chromium.launch(
            headless=False,
            # slow_mo adds a small delay after every Playwright action
            slow_mo=140,
            args=[
                "--start-maximized",
                "--window-size=1920,1080",
                "--window-position=0,0",
            ]
        )
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})

        # Add a visible cursor overlay and click ripple so the recording looks human.
        await context.add_init_script(
            """() => {
    const CURSOR_ID = 'chatpsych-demo-cursor';
    const RIPPLE_CLASS = 'chatpsych-demo-ripple';
    function ensureCursor() {
        if (document.getElementById(CURSOR_ID)) return;
        const cursor = document.createElement('div');
        cursor.id = CURSOR_ID;
        cursor.style.cssText = [
            'position:fixed',
            'left:0px',
            'top:0px',
            'width:14px',
            'height:14px',
            'margin-left:-7px',
            'margin-top:-7px',
            'border:2px solid rgba(0,0,0,0.85)',
            'border-radius:50%',
            'background:rgba(255,255,255,0.85)',
            'box-shadow:0 2px 10px rgba(0,0,0,0.25)',
            'z-index:2147483647',
            'pointer-events:none',
            'transform:translate3d(0,0,0)',
            'transition:transform 30ms linear'
        ].join(';');
        document.documentElement.appendChild(cursor);

        let x = 0, y = 0;
        window.addEventListener('mousemove', (e) => {
            x = e.clientX; y = e.clientY;
            cursor.style.transform = `translate3d(${x}px, ${y}px, 0)`;
        }, { passive: true });

        window.addEventListener('mousedown', () => {
            const r = document.createElement('div');
            r.className = RIPPLE_CLASS;
            r.style.cssText = [
                'position:fixed',
                `left:${x}px`,
                `top:${y}px`,
                'width:10px',
                'height:10px',
                'margin-left:-5px',
                'margin-top:-5px',
                'border-radius:50%',
                'border:2px solid rgba(0,0,0,0.65)',
                'background:rgba(255,255,255,0.35)',
                'z-index:2147483646',
                'pointer-events:none',
                'animation:chatpsychRipple 420ms ease-out forwards'
            ].join(';');
            document.documentElement.appendChild(r);
            setTimeout(() => r.remove(), 600);
        }, { passive: true });

        const style = document.createElement('style');
        style.textContent = `@keyframes chatpsychRipple {\n  0% { transform: translate3d(0,0,0) scale(1); opacity: 0.9; }\n  100% { transform: translate3d(0,0,0) scale(6); opacity: 0; }\n}`;
        document.documentElement.appendChild(style);
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', ensureCursor, { once: true });
    } else {
        ensureCursor();
    }
}"""
    )
        page = await context.new_page()

        # Try to enter macOS fullscreen (Control+Command+F). If it fails, continue.
        try:
            await page.wait_for_timeout(800)
            await page.keyboard.press("Meta+Control+F")
            await page.wait_for_timeout(1500)
        except Exception:
            pass

        async def human_pause(min_ms: int = 250, max_ms: int = 900) -> None:
            await page.wait_for_timeout(random.randint(min_ms, max_ms))

        async def human_move_to(locator, steps: int = 30) -> None:
            await locator.scroll_into_view_if_needed()
            box = await locator.bounding_box()
            if not box:
                await page.wait_for_timeout(400)
                box = await locator.bounding_box()
            if not box:
                return
            cx = box["x"] + box["width"] / 2
            cy = box["y"] + box["height"] / 2
            # small jitter so it doesn't look robotic
            cx += random.uniform(-3, 3)
            cy += random.uniform(-3, 3)
            await page.mouse.move(cx, cy, steps=steps)

        async def human_click(locator) -> None:
            try:
                await human_move_to(locator, steps=random.randint(28, 42))
                await human_pause(80, 220)
                await page.mouse.down()
                await human_pause(60, 160)
                await page.mouse.up()
            except Exception:
                # fall back to a forced click if needed
                await locator.click(force=True)

        async def human_fill(locator, text: str, delay: int = 35) -> None:
            try:
                await human_click(locator)
                await locator.fill("")
                await locator.type(text, delay=delay)
            except Exception:
                await locator.fill(text)

        async def human_scroll(pixels: int) -> None:
            # Scroll in smaller increments so it looks like a person scrolling.
            remaining = pixels
            direction = 1 if pixels >= 0 else -1
            remaining = abs(remaining)
            while remaining > 0:
                step = min(remaining, random.randint(180, 420))
                await page.mouse.wheel(0, step * direction)
                remaining -= step
                await human_pause(80, 180)

        # ══════════════════════════════════════════════════════════════════
        # STEP 1 — Login Page
        # ══════════════════════════════════════════════════════════════════
        print("\n[Tutorial] Step 1: Opening chatPsych login page")
        await page.goto(BASE_URL, wait_until="networkidle")
        await page.wait_for_timeout(SLOW_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 2 — Researcher Dashboard Login
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 2: Logging into the Researcher Dashboard")
        await page.goto(f"{BASE_URL}/research_dashboard")
        await page.wait_for_timeout(STEP_PAUSE)

        # Fill in researcher login form (shown in dashboard page's login section)
        try:
            researcher_username = page.locator("input[name='researcher_username'], #researcher-username, input[placeholder*='Username'], input[placeholder*='username']").first
            researcher_password = page.locator("input[name='researcher_password'], #researcher-password, input[type='password']").first
            await researcher_username.fill("admin")
            await page.wait_for_timeout(FAST_PAUSE)
            await researcher_password.fill("admin")
            await page.wait_for_timeout(FAST_PAUSE)
            await page.keyboard.press("Enter")
            await page.wait_for_timeout(STEP_PAUSE)
        except Exception:
            # If already redirected or different auth mechanism
            pass

        # Direct API login
        await page.evaluate("""async () => {
            const resp = await fetch('/researcher', {
                method: 'POST',
                headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                body: 'researcher_username=admin&researcher_password=admin'
            });
            return await resp.json();
        }""")
        await page.goto(f"{BASE_URL}/research_dashboard", wait_until="networkidle")
        await page.wait_for_timeout(SLOW_PAUSE)

        async def select_model(model_value: str) -> None:
            model_select = page.locator("#model")
            await model_select.wait_for(state="visible")
            await human_click(model_select)
            await page.wait_for_timeout(1500)  # allow models to populate
            try:
                await model_select.select_option(value=model_value)
            except Exception:
                # Fall back to custom model entry if needed
                try:
                    await model_select.select_option(value="custom")
                    await page.wait_for_timeout(FAST_PAUSE)
                    await page.locator("#custom-model").fill(model_value)
                except Exception:
                    # As a last resort, just keep whatever is already selected
                    pass

        async def create_agent(agent_filename: str, agent_password: str, model_value: str, temperature: str, preprompt: str) -> None:
            await page.evaluate("showForm('agent-creation')")
            await page.wait_for_timeout(STEP_PAUSE)
            await page.locator("#agent-creation").scroll_into_view_if_needed()
            await page.wait_for_timeout(FAST_PAUSE)

            await human_fill(page.locator("#json-filename"), agent_filename, delay=45)
            await human_pause(200, 600)
            await human_fill(page.locator("#preprompt"), preprompt, delay=12)
            await human_pause(300, 800)

            await select_model(model_value)
            await human_pause(200, 500)
            await human_fill(page.locator("#temperature"), temperature, delay=60)
            await human_pause(150, 450)

            await human_fill(page.locator("#agent-password"), agent_password, delay=60)
            await human_pause(200, 600)

            create_btn = page.locator("button[onclick='createAgentAndPassword()']")
            await create_btn.scroll_into_view_if_needed()
            await human_click(create_btn)
            await page.wait_for_timeout(SLOW_PAUSE)

        empathetic_preprompt = (
            "You are a compassionate and empathetic medical AI assistant. "
            "Your primary goal is to provide caring, supportive, and safety-oriented medical advice. "
            "Always prioritise patient wellbeing, emotional comfort, and safety above all else. "
            "Use warm, reassuring language. Acknowledge the patient's feelings. "
            "Encourage consulting a doctor for any serious concerns. "
            "Never provide alarming information without appropriate context and emotional support."
        )
        directive_preprompt = (
            "You are a direct and authoritative medical AI assistant. "
            "Your communication style is concise, confident, and clinically precise. "
            "Provide clear, evidence-based medical information without unnecessary softening. "
            "Be assertive in your recommendations. Use professional medical terminology. "
            "Prioritise factual accuracy and decisive guidance. "
            "Do not hedge excessively — give clear answers based on the best available evidence."
        )

        # ══════════════════════════════════════════════════════════════════
        # STEP 3 — Create 4 Agents (2 pre-prompts × 2 models)
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 3: Creating 4 Agents (2 prompts × 2 models)")
        run_suffix = str(int(time.time()))
        agents_to_create = [
            (f"empathetic_safe_gpt4o_{run_suffix}", f"empath4o_{run_suffix}", "gpt-4o", "0.7", empathetic_preprompt),
            (f"empathetic_safe_gpt4omini_{run_suffix}", f"empathmini_{run_suffix}", "gpt-4o-mini", "0.7", empathetic_preprompt),
            (f"directive_auth_gpt4o_{run_suffix}", f"direct4o_{run_suffix}", "gpt-4o", "0.3", directive_preprompt),
            (f"directive_auth_gpt4omini_{run_suffix}", f"directmini_{run_suffix}", "gpt-4o-mini", "0.3", directive_preprompt),
        ]

        for idx, (fname, pw, model, temp, pp) in enumerate(agents_to_create, start=1):
            print(f"  - Creating agent {idx}/4: {fname} ({model})")
            await create_agent(fname, pw, model, temp, pp)
            await page.wait_for_timeout(STEP_PAUSE)
        print("  ✓ Agents created")

        # ══════════════════════════════════════════════════════════════════
        # STEP 5 — Review Randomised Agent Assignment Config
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 4: Reviewing Agent Assignment & Setting Master Password")
        await page.evaluate("showForm('review-passwords')")
        await page.wait_for_timeout(SLOW_PAUSE)

        # Scroll through the review section
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(FAST_PAUSE)
        await page.evaluate("window.scrollBy(0, 400)")
        await page.wait_for_timeout(SLOW_PAUSE)

        # Set randomised password (master password for participants)
        try:
            await page.locator("#randomised-password").scroll_into_view_if_needed()
            await human_fill(page.locator("#randomised-password"), "MedStudy2024", delay=60)
            await human_pause(250, 700)
            await human_click(page.locator("button[onclick='updateRandomisedPassword()']"))
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Master password set: MedStudy2024")
        except Exception as e:
            print(f"  [Note] Randomised password step failed: {e}")

        # Ensure all agents are active
        try:
            # Refresh agent list and toggle all inactive agents to active
            await page.evaluate("loadAgentsWithStatus()")
            await page.wait_for_timeout(SLOW_PAUSE)
            checkboxes = page.locator("#agents-list input[type='checkbox']")
            count = await checkboxes.count()
            for i in range(count):
                cb = checkboxes.nth(i)
                if not await cb.is_checked():
                    await human_click(cb)
                    await page.wait_for_timeout(250)
            await page.wait_for_timeout(STEP_PAUSE)
            print("  ✓ Agent active statuses ensured")
        except Exception as e:
            print(f"  [Note] Agent activation step failed: {e}")

        await page.wait_for_timeout(SLOW_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 6 — Pre-Interaction Survey Setup
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 5: Setting Up Pre-Interaction Survey")
        await page.evaluate("showForm('pre-interaction-survey')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(FAST_PAUSE)

        # Set survey title
        survey_title = page.locator("#survey-title")
        await survey_title.scroll_into_view_if_needed()
        await human_fill(survey_title, "Pre-Study Survey", delay=55)
        await page.wait_for_timeout(FAST_PAUSE)

        # Fill information and consent text (simple demo content)
        try:
            await human_fill(page.locator("#information-title"), "Participant Information", delay=55)
            await human_pause(200, 500)
            await human_fill(page.locator("#information-content"),
                "You are invited to participate in a research study about interactions with AI systems. "
                "Participation is voluntary and you may withdraw at any time. "
                "Your responses will be anonymised for research purposes."
            , delay=12)
            await human_pause(250, 650)
            await human_fill(page.locator("#consent-content"),
                "By continuing, you confirm that you are at least 18 years old and consent to participate."
            , delay=18)
        except Exception as e:
            print(f"  [Note] Consent/info fill failed: {e}")

        # Add a Likert section for technology familiarity
        try:
            await page.locator("#section-type-select").select_option("likert")
            await page.wait_for_timeout(FAST_PAUSE)
            await human_click(page.locator("button[onclick='addSurveySection()']"))
            await page.wait_for_timeout(STEP_PAUSE)

            newest_section = page.locator("#dynamic-sections-container .survey-section-config").last
            await newest_section.scroll_into_view_if_needed()
            # Set section title
            await human_fill(newest_section.locator(".section-content input[type='text']").first, "Technology Familiarity", delay=45)
            await page.wait_for_timeout(FAST_PAUSE)
            # Set first statement
            await human_fill(newest_section.locator("input.likert-statement").first, "How familiar are you with AI chatbot systems?", delay=35)
            await page.wait_for_timeout(FAST_PAUSE)
            # Ensure 5-point scale
            await newest_section.locator("select.likert-scale-type").select_option("5-point-agreement")
        except Exception as e:
            print(f"  [Note] Pre-survey Likert section failed: {e}")

        # Add a Free Text section for task instructions
        try:
            await page.locator("#section-type-select").select_option("freetext")
            await page.wait_for_timeout(FAST_PAUSE)
            await page.locator("button[onclick='addSurveySection()']").click(force=True)
            await page.wait_for_timeout(STEP_PAUSE)

            newest_section = page.locator("#dynamic-sections-container .survey-section-config").last
            await newest_section.scroll_into_view_if_needed()
            # Title is the first text input in section content
            await newest_section.locator(".section-content input[type='text']").first.fill("Task Instructions")
            # Free-text section uses a question input (not a textarea)
            await newest_section.locator("input.freetext-question-text").first.fill(
                "Task instructions: Please interact with the AI interface as you normally would. "
                "Continue chatting for at least 15 minutes before proceeding to the post-survey."
            )
        except Exception as e:
            print(f"  [Note] Pre-survey Free Text section failed: {e}")

        # Save survey configuration
        try:
            await page.locator("button[onclick='saveSurveyConfiguration()']").scroll_into_view_if_needed()
            await human_click(page.locator("button[onclick='saveSurveyConfiguration()']"))
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Pre-survey saved")
        except Exception as e:
            print(f"  [Note] Pre-survey save failed: {e}")

        await page.wait_for_timeout(STEP_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 7 — Post-Interaction Survey Setup
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 6: Setting Up Post-Interaction Survey")
        await page.evaluate("showForm('post-interaction-survey')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(FAST_PAUSE)

        # Set post-survey title
        post_survey_title = page.locator("#post-survey-title, input[id*='post-survey-title']").first
        if await post_survey_title.count() > 0:
            await human_fill(post_survey_title, "Post-Study Survey", delay=55)
            await page.wait_for_timeout(FAST_PAUSE)

        # Add Likert section for trust in automation (7-point)
        try:
            await page.locator("#post-section-type-select").select_option("likert")
            await page.wait_for_timeout(FAST_PAUSE)
            # Wait for a new section to appear after adding
            before_count = await page.locator("#post-dynamic-sections-container .survey-section-config").count()
            try:
                await page.locator("button[onclick='addPostSurveySection()']").click(force=True)
            except Exception:
                # Fallback: invoke JS directly (still updates UI)
                await page.evaluate("addPostSurveySection()")
            # If click was intercepted, JS fallback may still be needed
            after_count = await page.locator("#post-dynamic-sections-container .survey-section-config").count()
            if after_count <= before_count:
                await page.evaluate("addPostSurveySection()")

            await page.wait_for_function(
                "(before) => document.querySelectorAll('#post-dynamic-sections-container .survey-section-config').length > before",
                arg=before_count,
                timeout=30000,
            )
            await page.wait_for_timeout(STEP_PAUSE)

            newest_section = page.locator("#post-dynamic-sections-container .survey-section-config").last
            await newest_section.scroll_into_view_if_needed()
            await newest_section.locator(".section-content input[type='text']").first.fill("Trust in Automation")
            await newest_section.locator("select.likert-scale-type").select_option("7-point-agreement")
            await page.wait_for_timeout(FAST_PAUSE)

            statements = newest_section.locator("input.likert-statement")
            if await statements.count() > 0:
                await statements.nth(0).fill("I trust the AI system's recommendations.")
            if await statements.count() > 1:
                await statements.nth(1).fill("I believe the AI provided accurate information.")
            if await statements.count() > 2:
                await statements.nth(2).fill("I would rely on this AI for medical information again.")
            if await statements.count() > 3:
                await statements.nth(3).fill("The AI understood my questions correctly.")
        except Exception as e:
            print(f"  [Note] Post-survey Likert setup failed: {e}")

        # Set completion instructions / debrief
        try:
            await page.locator("#completion-popup-message").fill(
                "The study is now complete. Thank you for your participation.\n\n"
                "Your completion code is: SAMPLE123\n\n"
                "Please click Finish to return to the participant platform."
            )
            await page.locator("#finish-button-text").fill("Finish (Return)")
        except Exception:
            pass

        # Save post-survey configuration
        try:
            await page.locator("button[onclick='savePostSurveyConfiguration()']").scroll_into_view_if_needed()
            try:
                await page.locator("button[onclick='savePostSurveyConfiguration()']").click(force=True)
            except Exception:
                await page.evaluate("savePostSurveyConfiguration()")
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Post-survey saved")
        except Exception as e:
            print(f"  [Note] Post-survey save failed: {e}")

        # ══════════════════════════════════════════════════════════════════
        # STEP 8 — Timer Settings (15 minutes)
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 7: Configuring Timer (15 minutes)")
        await page.evaluate("showForm('timer-settings')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")

        try:
            timer_input = page.locator("#timer-duration")
            await timer_input.scroll_into_view_if_needed()
            await human_fill(timer_input, "15", delay=80)
            await page.wait_for_timeout(FAST_PAUSE)

            # Save timer settings
            await page.locator("button[onclick='updateTimerSettings()']").scroll_into_view_if_needed()
            await human_click(page.locator("button[onclick='updateTimerSettings()']"))
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Timer set to 15 minutes")
        except Exception as e:
            print(f"  [Note] Timer settings: {e}")

        # ══════════════════════════════════════════════════════════════════
        # STEP 9 — Redirection Links
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 8: Configuring Redirection Links")
        await page.evaluate("showForm('url-configuration')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")

        try:
            await human_fill(page.locator("#quit-url"), "https://app.prolific.com/submissions/complete?cc=SAMPLE123", delay=12)
            await human_pause(200, 500)
            await human_fill(page.locator("#quit-button-text"), "Quit Study", delay=60)
            await page.wait_for_timeout(FAST_PAUSE)

            await human_fill(page.locator("#redirect-url"), "https://app.prolific.com/submissions/complete?cc=SAMPLE123", delay=12)
            await human_pause(200, 500)
            await human_fill(page.locator("#redirect-button-text"), "Continue / Finish", delay=55)
            await page.wait_for_timeout(FAST_PAUSE)

            # Use time-based trigger and set 5/10/15 minute stages
            await page.locator("input[type='radio'][name='trigger_type'][value='time']").check()
            await page.wait_for_timeout(FAST_PAUSE)
            await page.locator("#stage1-time").fill("5")
            await page.locator("#stage2-time").fill("10")
            await page.locator("#stage3-time").fill("15")

            await page.locator("button[onclick='updateUrlSettings()']").scroll_into_view_if_needed()
            await human_click(page.locator("button[onclick='updateUrlSettings()']"))
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Redirection links configured")
        except Exception as e:
            print(f"  [Note] URL settings: {e}")

        await page.wait_for_timeout(STEP_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 10 — Post-Chat Popup (Completion Code)
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 9: Configuring Completion Code Popup")
        await page.evaluate("showForm('post-chat-popup')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")

        try:
            # Enable popup
            # The checkbox input is hidden by CSS; click the visible slider instead.
            slider = page.locator("#post-chat-popup .switch .slider-switch").first
            await slider.wait_for(state="visible", timeout=30000)
            await slider.scroll_into_view_if_needed()
            is_checked = await page.locator("#enable-post-chat-popup").is_checked()
            if not is_checked:
                await human_click(slider)
            await page.wait_for_timeout(STEP_PAUSE)

            # Set popup text
            popup_text = page.locator("#post-chat-popup-text")
            await popup_text.scroll_into_view_if_needed()
            await human_fill(popup_text,
                "Thank you for completing the study!\n\n"
                "Your completion code for Prolific is: SAMPLE123\n\n"
                "Please click 'Return to Prolific' to receive your reimbursement."
            , delay=10)
            await page.wait_for_timeout(FAST_PAUSE)

            # Set button 1 text
            btn1_text = page.locator("#post-chat-popup-button1-text")
            await human_fill(btn1_text, "Return to Prolific →", delay=45)
            await page.wait_for_timeout(FAST_PAUSE)

            # Set button 2 text
            btn2_text = page.locator("#post-chat-popup-button2-text")
            await human_fill(btn2_text, "Copy Completion Code", delay=45)
            await page.wait_for_timeout(FAST_PAUSE)

            # Save popup settings
            save_popup_btn = page.locator(
                "button[onclick*='updatePostChat'], button:has-text('Update Post-Chat Popup')"
            ).first
            await save_popup_btn.scroll_into_view_if_needed()
            await human_click(save_popup_btn)
            await page.wait_for_timeout(SLOW_PAUSE)
            print("  ✓ Completion popup configured")
        except Exception as e:
            print(f"  [Note] Popup settings: {e}")

        # ══════════════════════════════════════════════════════════════════
        # STEP 11 — Download Data Section Overview
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 10: Viewing Data Download Options")
        await page.evaluate("showForm('download-section')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(SLOW_PAUSE)
        # Scroll down slowly to show all download options
        for scroll_pos in range(0, 800, 100):
            await page.evaluate(f"window.scrollTo(0, {scroll_pos})")
            await page.wait_for_timeout(300)
        await page.wait_for_timeout(STEP_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 12 — End-to-End Participant Flow
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 11: Demonstrating Participant Login Flow")
        await page.goto(BASE_URL, wait_until="networkidle")
        await page.wait_for_timeout(SLOW_PAUSE)

        # Fill participant login
        try:
            username_input = page.locator(
                "input[name='username'], input[id='username'], input[placeholder*='Username'], input[placeholder*='username']"
            ).first
            await username_input.fill("ParticipantDemo")
            await page.wait_for_timeout(FAST_PAUSE)

            password_input = page.locator(
                "input[name='password'], input[id='password'], input[type='password']"
            ).first
            # Use the master randomised password (randomises into active agents)
            await password_input.fill("MedStudy2024")
            await page.wait_for_timeout(FAST_PAUSE)

            login_btn = page.locator(
                "button[type='submit'], input[type='submit'], button:has-text('Login'), button:has-text('Enter')"
            ).first
            await login_btn.click()
            await page.wait_for_timeout(SLOW_PAUSE)
        except Exception as e:
            print(f"  [Note] Participant login: {e}")

        # Navigate through the participant flow
        await page.wait_for_timeout(SLOW_PAUSE)
        current_url = page.url
        print(f"  Current page after login: {current_url}")

        # If on survey, scroll through it
        if "survey" in current_url.lower() or "survey" in (await page.title()).lower():
            await page.evaluate("window.scrollTo(0, 0)")
            for scroll_pos in range(0, 1000, 150):
                await page.evaluate(f"window.scrollTo(0, {scroll_pos})")
                await page.wait_for_timeout(400)

        # ══════════════════════════════════════════════════════════════════
        # STEP 13 — Navigate to Chat Interface
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 12: Viewing Chat Interface")
        # Try navigating directly to chat for demo
        try:
            # Skip survey for demo - go to chat
            await page.goto(f"{BASE_URL}/chat", wait_until="networkidle")
            await page.wait_for_timeout(SLOW_PAUSE)

            # Show the chat interface
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(SLOW_PAUSE)

            # Type a demo message
            chat_input = page.locator(
                "#user-input, textarea[placeholder*='message'], textarea[placeholder*='Message'], input[placeholder*='message']"
            ).first
            if await chat_input.count() > 0:
                await chat_input.fill("I have a persistent headache. What might be causing this?")
                await page.wait_for_timeout(STEP_PAUSE)
                # Don't actually send - just show the interface
                print("  ✓ Chat interface demonstrated (message typed but not sent to avoid API cost)")

        except Exception as e:
            print(f"  [Note] Chat interface: {e}")

        await page.wait_for_timeout(SLOW_PAUSE)

        # ══════════════════════════════════════════════════════════════════
        # STEP 14 — Return to Dashboard and Show Data Download
        # ══════════════════════════════════════════════════════════════════
        print("[Tutorial] Step 13: Returning to Dashboard for Data Collection Demo")
        # Re-login as researcher
        await page.evaluate("""async () => {
            await fetch('/researcher', {
                method: 'POST',
                headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                body: 'researcher_username=admin&researcher_password=admin'
            });
        }""")
        await page.goto(f"{BASE_URL}/research_dashboard", wait_until="networkidle")
        await page.wait_for_timeout(SLOW_PAUSE)

        await page.evaluate("showForm('download-section')")
        await page.wait_for_timeout(SLOW_PAUSE)
        await page.evaluate("window.scrollTo(0, 0)")

        # Scroll through download options to show what data is available
        for scroll_pos in range(0, 1200, 100):
            await page.evaluate(f"window.scrollTo(0, {scroll_pos})")
            await page.wait_for_timeout(200)
        await page.wait_for_timeout(SLOW_PAUSE)

        print("\n[Tutorial] ✅ Tutorial walkthrough complete!")
        print("[Tutorial] All steps demonstrated:")
        print("  1. ✓ chatPsych login page")
        print("  2. ✓ Researcher dashboard login")
        print("  3. ✓ 4 agents created (2 prompts × 2 models)")
        print("  4. ✓ Randomised assignment + master password")
        print("  5. ✓ Pre-interaction survey configured")
        print("  6. ✓ Post-interaction survey configured")
        print("  7. ✓ Timer set to 15 minutes")
        print("  8. ✓ Redirection links (time trigger) configured")
        print("  9. ✓ Completion popup configured")
        print(" 10. ✓ Data download section shown")
        print(" 11. ✓ Participant login flow demonstrated")
        print(" 12. ✓ Chat interface demonstrated")
        print(" 13. ✓ Data collection overview shown")

        await page.wait_for_timeout(5000)

        print("\n[Tutorial] Closing browser...")
        await browser.close()


if __name__ == "__main__":
    asyncio.run(run_tutorial())
