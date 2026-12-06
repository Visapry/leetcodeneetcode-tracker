# LeetCode + NeetCode tracker Setup

<img width="832" height="38" alt="image" src="https://github.com/user-attachments/assets/0242ff59-cfe5-4520-9b4e-b54d707f0454" />


This logs every problem you solve on LeetCode and NeetCode, with how long it took, and shows it on a shared dashboard. You need a browser (Chrome or Opera GX).

You will be sent four things by me: a script file (`leetcode-tracker.user.js`), a **backend URL**, your personal **API key**, and a **dashboard link with a login**. Keep the API key private.

## 1. Install Tampermonkey

- **Chrome:** https://www.tampermonkey.net/ (or the Chrome Web Store)
- **Opera GX:** first install https://addons.opera.com/extensions/details/install-chrome-extensions/ , then install Tampermonkey from https://www.tampermonkey.net/

You may need to enable user scripts: open `chrome://extensions`, click **Details** on Tampermonkey, and switch on **Allow User Scripts** (or turn on **Developer mode** at the top right of the extensions page).

## 2. Install the script

1. Click the Tampermonkey icon, then **Create a new script**.
2. Select everything in the editor and delete it.
3. Copy and paste `leetcode-tracker.user.js` into Tampermonkey.
4. Press **Ctrl+S** to save.

## 3. Enter your details

1. Open any problem page on https://leetcode.com or https://neetcode.io. Refresh the tab if it was previously open.
2. Click the Tampermonkey icon. The script's menu items are listed under it.
3. Choose **Set backend URL** and paste the backend URL you were sent.
4. Choose **Set API key** and paste your API key.

## 4. Check that it works

Solve any problem and press **Submit**. Then open the dashboard link and sign in with the login you were sent. Your solve should appear within a minute.

## Good to know

- Time is counted while the problem's tab is visible on screen, whether or not the window has focus.
- Only accepted submissions are logged. **Run**, wrong answers and errors are ignored.
- Solving the same problem again counts as another solve in the time charts, but only once in "Unique problems".
- If the server is unreachable, solves are saved in the browser and sent automatically later.
- The script reads responses from leetcode.com and neetcode.io only to detect accepted submissions. It sends the problem, your time and the language to the backend, not your code :P
- If nothing appears, open the browser console (F12) on a problem page and look for lines starting with `[lc-tracker]`, then send them to me.
