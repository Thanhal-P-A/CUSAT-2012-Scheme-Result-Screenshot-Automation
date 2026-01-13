# cusat_screenshot_if_result_final.py
"""
Automates CUSAT result pages:
- Clicks each result link (table rows) in reverse order (TOTAL -> 1)
- Submits registration number
- Waits for final result page to load
- Strictly detects a real result by checking the adjacent cell next to "Registration Number"
  (ignores input elements and requires digits) OR by exact REG_NO found in body
- Saves a full-page screenshot only when a real result is present
- Saves a debug screenshot when no result detected for later inspection
"""

import time, os, random, traceback, sys
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

def get_reg_no():
    # Priority 1: command line argument
    if len(sys.argv) > 1:
        return sys.argv[1]

    # Priority 2: interactive input
    reg = input("Enter REGISTRATION NUMBER: ").strip()
    if not reg:
        print("ERROR: Registration number cannot be empty.")
        sys.exit(1)
    return reg

REG_NO = get_reg_no()
print("Using REG_NO:", REG_NO)

# ---------- CONFIG ----------
LIST_URL = "http://exam.cusat.ac.in/erp5/cusat/Cusat-Home/home_oldresults#"
OUT_DIR = "cusat_results_2012_scheme_" + REG_NO # screenshots saved here
TYPE_FAST = True                # send whole string at once
WAIT_SHORT = 0.2
DETECT_TIMEOUT = 0.5            # detection timeout after submit
RANDOM_DELAY = True             # add small random sleep between iterations
# -----------------------------

os.makedirs(OUT_DIR, exist_ok=True)

options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
# options.add_argument("--headless=new")  # enable when confident it runs well headless
driver = webdriver.Chrome(options=options)


def safe_get(url):
    try:
        driver.get(url)
    except WebDriverException as e:
        print("Navigation error:", e)
        raise

def find_anchor_by_index(i, table_child, cell_selector):
    """
    Finds the i-th anchor under rows matched by:
      `table:nth-child(table_child) > tbody > tr <cell_selector> a`
    Returns { href, outer } or None.
    """
    js = """
      try {
        const idx = arguments[0] - 1;
        const tableChild = arguments[1];
        const cellSel = arguments[2] || 'td:nth-child(3)';
        const selector = "table:nth-child(" + tableChild + ") > tbody > tr " + cellSel + " a";
        const nodes = Array.from(document.querySelectorAll(selector));
        if (nodes[idx]) {
          return { href: nodes[idx].getAttribute('href') || nodes[idx].href, outer: nodes[idx].outerHTML };
        }
        return null;
      } catch (e) {
        return null;
      }
    """
    try:
        return driver.execute_script(js, i, table_child, cell_selector)
    except Exception:
        return None

def click_anchor_by_index(i, table_child, cell_selector):
    """
    Click the i-th anchor using the same selector as find_anchor_by_index.
    Returns True if click attempted.
    """
    js = """
      try {
        const idx = arguments[0] - 1;
        const tableChild = arguments[1];
        const cellSel = arguments[2] || 'td:nth-child(3)';
        const selector = "table:nth-child(" + tableChild + ") > tbody > tr " + cellSel + " a";
        const nodes = Array.from(document.querySelectorAll(selector));
        if (!nodes[idx]) return false;
        try { nodes[idx].click(); return true; } catch(e) {}
        try { nodes[idx].dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true})); return true; } catch(e2) {}
        return false;
      } catch(e) {
        return false;
      }
    """
    try:
        return driver.execute_script(js, i, table_child, cell_selector)
    except Exception:
        return False

def submit_dynamic_form(form_id):
    js_submit = f"""
      (function(){{
        try {{
          var f = document.getElementById(arguments[0]);
          if (f) {{ f.submit(); return 'submitted:' + arguments[0]; }}
          var btn = document.querySelector('#reg1, #' + arguments[0] + ' input[type="submit"]');
          if (btn) {{ try{{ btn.click(); }}catch(e){{}}; return 'clicked-button'; }}
          if (document.forms && document.forms.length>0) {{ document.forms[0].submit(); return 'submitted:first-form'; }}
          return 'no-form-found';
        }} catch(e) {{ return 'js-error:' + (e && e.message ? e.message : e); }}
      }})();"""
    try:
        return driver.execute_script(js_submit)
    except Exception as e:
        return f"submit-exec-error: {e}"

def type_reg_fast():
    try:
        el = driver.find_element(By.CSS_SELECTOR, "input#txtboxToFilter")
        el.clear()
        if TYPE_FAST:
            el.send_keys(REG_NO)
        else:
            for ch in REG_NO:
                el.send_keys(ch)
                time.sleep(0.02)
        return True
    except Exception:
        return False


def take_fullpage_screenshot(save_path):
    try:
        # compute page full dimensions
        total_width = driver.execute_script(
            "return Math.max(document.body.scrollWidth, document.documentElement.scrollWidth, document.body.offsetWidth, document.documentElement.offsetWidth);")
        total_height = driver.execute_script(
            "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight, document.body.offsetHeight, document.documentElement.offsetHeight);")
        orig_size = driver.get_window_size()
        # set window size (some systems have max width; ensure a minimum width)
        driver.set_window_size(max(total_width + 20, 1200), total_height + 20)
        time.sleep(0.35)
        driver.save_screenshot(save_path)
        # restore
        driver.set_window_size(orig_size['width'], orig_size['height'])
        return True
    except Exception:
        try:
            driver.save_screenshot(save_path)
            return True
        except Exception:
            return False

def page_has_result(timeout=DETECT_TIMEOUT):
    """
    Strict detection:
      - Return True only if:
          a) the exact REG_NO is present in the main document or same-origin iframes, OR
          b) the adjacent table cell next to 'Registration Number' contains digits (3+)
      - Do NOT accept keywords alone.
    Returns (found_bool, found_value_or_None)
    """
    keywords = ["GRADE CARD", "Subject Code", "Marks (Grade)", "Student Name"]
    end = time.time() + timeout
    while time.time() < end:
        try:
            # 1) Check for exact REG_NO in main document
            try:
                body = driver.find_element(By.TAG_NAME, "body").text
                if REG_NO in body:
                    return True, REG_NO
            except Exception:
                pass

            # 2) Check same-origin iframes for exact REG_NO
            try:
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for idx, f in enumerate(iframes):
                    try:
                        text = driver.execute_script("return arguments[0].contentDocument ? arguments[0].contentDocument.body.innerText : ''", f) or ""
                        if REG_NO in text:
                            return True, REG_NO
                    except Exception:
                        # cross-origin iframe -> skip
                        pass
            except Exception:
                pass

            # 3) Strict adjacent-cell numeric check near "Registration Number"
            js_label = """
            try {
              const isDigits = s => !!(s && /\\d{3,}/.test(s));
              const nodes = Array.from(document.querySelectorAll('td, th, div, span'));
              const candidates = nodes.filter(n => n.innerText && n.innerText.trim().includes('Registration Number'));
              for (const label of candidates) {
                let adjacentText = null;
                if (label.tagName.toLowerCase() === 'td' || label.tagName.toLowerCase() === 'th') {
                  const row = label.parentElement;
                  if (row) {
                    const cells = Array.from(row.querySelectorAll('td, th'));
                    const idx = cells.indexOf(label);
                    if (idx >= 0 && idx < cells.length - 1) {
                      const candidate = cells[idx + 1];
                      const cloned = candidate.cloneNode(true);
                      cloned.querySelectorAll('input, select, textarea').forEach(el => el.remove());
                      adjacentText = cloned.innerText.trim();
                    }
                  }
                }
                if (!adjacentText && label.nextElementSibling) {
                  const cand = label.nextElementSibling;
                  const cloned = cand.cloneNode(true);
                  cloned.querySelectorAll('input, select, textarea').forEach(el => el.remove());
                  adjacentText = cloned.innerText.trim();
                }
                if (!adjacentText && label.parentElement && label.parentElement.nextElementSibling) {
                  const cand = label.parentElement.nextElementSibling;
                  const cloned = cand.cloneNode(true);
                  cloned.querySelectorAll('input, select, textarea').forEach(el => el.remove());
                  adjacentText = cloned.innerText.trim();
                }
                if (isDigits(adjacentText)) {
                  return {found:true, val: adjacentText};
                }
              }
              return {found:false, val:null};
            } catch(e) { return {found:false, val:null}; }
            """
            label_res = driver.execute_script(js_label)
            if label_res and label_res.get("found"):
                return True, label_res.get("val")

            # 4) If we get here nothing matched — but for debugging: detect keywords presence (do not accept)
            js_kw = """
              try {
                const body = (document.body && document.body.innerText) ? document.body.innerText.toUpperCase() : '';
                const kws = arguments[0];
                for (let k of kws) { if (body.indexOf(k.toUpperCase()) !== -1) return true; }
                return false;
              } catch(e) { return false; }
            """
            kw_present = driver.execute_script(js_kw, keywords)
            if kw_present:
                # keywords found but no REG_NO — log and continue waiting (do not accept)
                print("Page shows grade-card keywords but REG_NO not found yet.")
        except Exception:
            pass

        time.sleep(0.4)
    return False, None

def wait_for_readystate(timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if driver.execute_script("return document.readyState") == "complete":
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False

def process_row(i, table_child, cell_selector, form_prefix):
    print(f"\n--- Processing T{table_child} row {i} ---")
    safe_get(LIST_URL)
    time.sleep(WAIT_SHORT)

    # use flexible finder
    anchor = find_anchor_by_index(i, table_child, cell_selector)
    if not anchor:
        print(f"Anchor for row {i} (table_child={table_child}) not found - skipping")
        return {"i": i, "status": "no-anchor"}

    href = (anchor.get("href") or "").strip()
    print("anchor.href attr:", href)

    # determine click vs navigate as before
    do_click = False
    if href == "" or href == "#" or href.endswith("home_oldresults#") or href == LIST_URL:
        do_click = True

    try:
        if do_click:
            clicked = click_anchor_by_index(i, table_child, cell_selector)
            if not clicked:
                # fallback selenium click using the same selector
                try:
                    sel = f"table:nth-child({table_child}) > tbody > tr td:nth-child({i}) {cell_selector} a"
                    # fallback: find via query and JS click
                    driver.execute_script(
                        "var n = document.querySelectorAll(arguments[0]); if(n[arguments[1]-1]) n[arguments[1]-1].click();",
                        f"table:nth-child({table_child}) > tbody > tr {cell_selector} a", i)
                except Exception as e:
                    print("element click fallback failed:", e)
        else:
            driver.get(href)
    except Exception as e:
        print("Error performing click/navigation:", e)

    # Build dynamic form ID using provided prefix
    form_id = f"{form_prefix}{i}"
    # small wait
    time.sleep(0.8)

    # If the page requires typing regno in an input before submit (some tables), try to type:
    try:
        el = driver.find_element(By.CSS_SELECTOR, "input#txtboxToFilter")
        el.clear()
        if TYPE_FAST:
            el.send_keys(REG_NO)
        else:
            for ch in REG_NO:
                el.send_keys(ch)
                time.sleep(0.02)
    except Exception:
        pass

    submit_res = submit_dynamic_form(form_id)
    print("submit_res:", submit_res)

    # short pause to let navigation/rendering start
    time.sleep(0.6)

    # If new tab opened, switch to it (common for this site)
    try:
        if len(driver.window_handles) > 1:
            driver.switch_to.window(driver.window_handles[-1])
            print("Switched to newest tab for detection.")
    except Exception:
        pass

    # ensure DOM load
    wait_for_readystate(timeout=8)

    # Strict detection: only accept when REG_NO present or adjacent numeric cell has digits
    found_result, found_value = page_has_result(timeout=DETECT_TIMEOUT)
    print("Strict detection =>", found_result, found_value)

    if found_result:
        shot_path = os.path.join(OUT_DIR, f"Cusat_Result_{table_child}_{i}.png")
        ok = take_fullpage_screenshot(shot_path)
        print("Saved final screenshot:", ok, shot_path)
    else:
        print("Skipping final screenshot for row", i)

    # cleanup: close result tab if opened, return to list
    try:
        if len(driver.window_handles) > 1:
            driver.close()
            driver.switch_to.window(driver.window_handles[0])
        else:
            driver.get(LIST_URL)
    except Exception:
        pass

    # short random delay
    if RANDOM_DELAY:
        time.sleep(0.25 + random.random() * 0.6)
    else:
        time.sleep(0.4)

    return {"i": i, "status": "ok", "got_result": bool(found_result)}

if __name__ == "__main__":
    results = []
    try:
        # TABLE A (top table): table:nth-child(3) — anchors in 3rd column; forms myForm0121x1..myForm0121x185
        print("=== Processing Table-A (table:nth-child(3)) ===")
        for i in range(0, 185, 1):
            try:
                r = process_row(i, table_child=3, cell_selector="td:nth-child(3)", form_prefix="myForm0121x")
                results.append(r)
            except Exception as e:
                print("Exception in Table-A row", i, e)
                traceback.print_exc()
                safe_get(LIST_URL)

        # TABLE B (bottom table): table:nth-child(5) — anchors in any td; forms myForm0121..myForm01280
        print("=== Processing Table-B (table:nth-child(5)) ===")
        for i in range(0, 80, 1):
            try:
                # note form_prefix pattern from your screenshot: "myForm01280" etc.
                r = process_row(i, table_child=5, cell_selector="td", form_prefix="myForm012")
                results.append(r)
            except Exception as e:
                print("Exception in Table-B row", i, e)
                traceback.print_exc()
                safe_get(LIST_URL)
    finally:
        print("Done. Summary:")
        for r in results:
            print(r)
        driver.quit()
