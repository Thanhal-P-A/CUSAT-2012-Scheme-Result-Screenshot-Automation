# CUSAT 2012 Scheme Result Screenshot Automation

This Python automation tool allows **CUSAT 2012 Scheme** students to automatically fetch and save the mark list (result pages) from the official CUSAT 2012 examination portal.

After running the script, you will be prompted to enter your **Registration Number**.  
The tool will then:

✓ Navigate through the 2012 scheme result portal  
✓ Check each exam link  
✓ Take screenshots of available mark lists  
✓ Save them into a folder (only for exams the student actually appeared)

---

## Requirements

- Python 3.8+
- Google Chrome or Firefox (Chrome recommended)
- Internet connection

Uses:
- Selenium
- webdriver-manager

---

## Installation & Setup


## macOS

```
brew install python3
python3 -m venv venv
source venv/bin/activate
pip install selenium webdriver-manager
python3 cusat_2012_scheme_screenshot_if_result.py
```

## Linux (Ubuntu/Debian)

```
sudo apt update
sudo apt install python3 python3-venv python3-pip -y
python3 -m venv venv
source venv/bin/activate
pip install selenium webdriver-manager
python3 cusat_2012_scheme_screenshot_if_result.py
```

## Windows

```
python -m venv venv
venv\Scripts\activate
pip install selenium webdriver-manager
python cusat_2012_scheme_screenshot_if_result.py
```

---

## Troubleshooting

| Issue | Fix |
|---|---|
| Chrome not found | Install Chrome or switch to Firefox |
| Permission denied | Use venv / correct permissions |
| Driver mismatch | `pip install --upgrade webdriver-manager selenium` |
| No screenshots | Check registration number & portal availability |

---

## Notes

- Script only reads data, does not modify anything.
- Only shows exams actually attempted by the student.
- Intended for personal & educational use.

---
