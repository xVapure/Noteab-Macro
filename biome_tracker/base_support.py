import traceback
import pygetwindow as gw
from tkinter import messagebox, filedialog, simpledialog
import tkinter as tk
from PIL import Image, ImageTk
from datetime import datetime, timedelta, timezone
import ttkbootstrap as ttk
import logging
import shutil, glob
import atexit
import difflib
import itertools
import zipfile, subprocess, tempfile
import keyboard as kb
import json, requests, time, os, threading, re, webbrowser, random, keyboard, pyautogui, autoit, psutil, \
    locale, win32gui, win32process, win32con, ctypes, queue, mouse, sys, hashlib, asyncio, win32api, traceback
idle_mouse_tracker = None
idle_mouse_originals = {}


def install_idle_mouse_guard(tracker):
    global idle_mouse_tracker
    idle_mouse_tracker = tracker
    if idle_mouse_originals:
        return

    inputs = (
        (autoit, ("control_click", "control_click_by_handle", "control_move", "control_move_by_handle", "mouse_click", "mouse_click_drag", "mouse_down", "mouse_move", "mouse_up", "mouse_wheel")),
        (pyautogui, ("click", "doubleClick", "drag", "dragRel", "dragTo", "hscroll", "leftClick", "middleClick", "mouseDown", "mouseUp", "move", "moveRel", "moveTo", "rightClick", "scroll", "vscroll")),
        (mouse, ("click", "double_click", "drag", "move", "press", "release", "right_click", "wheel")),
    )

    def guard(original, action):
        def guarded(*args, **kwargs):
            try:
                idle = bool(idle_mouse_tracker.config.get("enable_idle_mode", False)) and not bool(getattr(idle_mouse_tracker, "reconnecting_state", False))
            except Exception:
                idle = False
            if idle and action not in ("mouse_up", "mouseUp", "release"):
                return None
            return original(*args, **kwargs)
        return guarded

    for module, names in inputs:
        for name in names:
            original = getattr(module, name, None)
            if callable(original):
                idle_mouse_originals[(module, name)] = original
                setattr(module, name, guard(original, name))


current_ver = os.environ.get("COTEAB_MACRO_VERSION", "v2.2.0-hotfix1")
rare_biomes = ["GLITCHED", "DREAMSPACE", "CYBERSPACE"]

class ConfigVar:
    def __init__(self, config: dict, key: str, default=None):
        self._cfg = config
        self._key = key
        self._default = default

    def get(self):
        return self._cfg.get(self._key, self._default)

    def set(self, value):
        self._cfg[self._key] = value


def fuzzy_match_any(text, candidates, threshold=0.6):
    try:
        import difflib
    except Exception:
        return False

    if not text:
        return False

    t = str(text).lower().strip()
    tokens = [tok for tok in re.split(r"\s+|[^a-z0-9]", t) if tok]

    for cand in candidates:
        c = str(cand).lower().strip()
        if not c:
            continue
        if c in t:
            return True
        try:
            whole_ratio = difflib.SequenceMatcher(None, c, t).ratio()
            if whole_ratio >= threshold:
                return True
        except Exception:
            pass
        for tok in tokens:
            try:
                if difflib.SequenceMatcher(None, c, tok).ratio() >= threshold:
                    return True
            except Exception:
                pass
    return False

def fuzzy_correct_item_name(text, mapping, threshold=0.6):
    try:
        import difflib
    except Exception:
        return text

    if not text:
        return text

    t = str(text).lower().strip()
    for mis, correct in mapping.items():
        if t == mis.lower().strip():
            return correct
    tokens = [tok for tok in re.split(r"\s+|[^a-z0-9]", t) if tok]

    best_score = 0.0
    best_correct = None
    best_key = None

    for mis, correct in mapping.items():
        mis_norm = str(mis).lower().strip()
        try:
            if mis_norm in t:
                return correct
        except Exception:
            pass
        try:
            score_whole = difflib.SequenceMatcher(None, t, mis_norm).ratio()
            if score_whole > best_score:
                best_score = score_whole
                best_correct = correct
                best_key = mis
        except Exception:
            pass
        for tok in tokens:
            try:
                score_tok = difflib.SequenceMatcher(None, tok, mis_norm).ratio()
                if score_tok > best_score:
                    best_score = score_tok
                    best_correct = correct
                    best_key = mis
            except Exception:
                pass

    if best_score >= float(threshold):
        return best_correct

    return text

class SnippingWidget:
    def __init__(self, root, config_key=None, callback=None):
        self.root = root
        self.config_key = config_key
        self.callback = callback
        self.snipping_window = None
        self.begin_x = None
        self.begin_y = None
        self.end_x = None
        self.end_y = None

    def start(self):
        self.snipping_window = tk.Toplevel(self.root)
        self.snipping_window.attributes('-fullscreen', True)
        self.snipping_window.attributes('-topmost', True)
        self.snipping_window.attributes('-alpha', 0.3)
        self.snipping_window.configure(bg="lightblue", cursor="cross_reverse")

        self.snipping_window.bind("<Button-1>", self.on_mouse_press)
        self.snipping_window.bind("<B1-Motion>", self.on_mouse_drag)
        self.snipping_window.bind("<ButtonRelease-1>", self.on_mouse_release)

        self.canvas = tk.Canvas(self.snipping_window, bg="lightblue", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.snipping_window.lift()
        self.snipping_window.focus_force()

    # hi im tea (ffffffffff)


    def on_mouse_press(self, event):
        self.begin_x = event.x
        self.begin_y = event.y
        self.canvas.delete("selection_rect")

    def on_mouse_drag(self, event):
        self.end_x, self.end_y = event.x, event.y
        self.canvas.delete("selection_rect")
        self.canvas.create_rectangle(self.begin_x, self.begin_y, self.end_x, self.end_y,
                                     outline="white", width=2, tag="selection_rect")

    def on_mouse_release(self, event):
        self.end_x = event.x
        self.end_y = event.y

        x1, y1 = min(self.begin_x, self.end_x), min(self.begin_y, self.end_y)
        x2, y2 = max(self.begin_x, self.end_x), max(self.begin_y, self.end_y)

        self.capture_region(x1, y1, x2, y2)
        self.snipping_window.destroy()

    def capture_region(self, x1, y1, x2, y2):
        if self.config_key:
            region = [x1, y1, x2 - x1, y2 - y1]
            print(f"Region for '{self.config_key}' set to {region}")

            if self.callback:
                self.callback(region)


class CalibrationManager:
    def __init__(self):
        self._queue = queue.Queue()
        self._window = None  # pywebview window ref

        self._tracker = None
        self._save_fn = None
        self._emit_fn = None
        self._overlay_window = None
        threading.Thread(target=self._tk_loop, daemon=True).start()

    def set_refs(self, window, tracker, save_fn, emit_fn):
        self._window = window
        self._tracker = tracker
        self._save_fn = save_fn
        self._emit_fn = emit_fn

    def request_calibration(self, config_key, window_type="point"):
        print(f"[CalibrationManager] Queued snip for '{config_key}', type: {window_type}")
        self._queue.put({"action": "calibrate", "key": config_key, "type": window_type})

    def request_display(self, config_key, label=None, duration_ms=2500):
        self._queue.put({
            "action": "display",
            "key": config_key,
            "label": label or str(config_key),
            "duration_ms": int(duration_ms) if duration_ms else 2500
        })

    def request_display_many(self, items, duration_ms=2500):
        self._queue.put({
            "action": "display_many",
            "items": items if isinstance(items, list) else [],
            "duration_ms": int(duration_ms) if duration_ms else 2500
        })

    def _destroy_overlay(self):
        try:
            if self._overlay_window is not None:
                try:
                    self._overlay_window.destroy()
                except Exception:
                    pass
                self._overlay_window = None
        except Exception:
            self._overlay_window = None

    def _render_calibration_overlay(self, root, value, label, duration_ms=2500):
        try:
            if not isinstance(value, (list, tuple)) or len(value) < 2:
                return

            self._destroy_overlay()
            overlay = ttk.Toplevel(root)
            overlay.overrideredirect(True)
            overlay.attributes("-topmost", True)
            try:
                overlay.attributes("-alpha", 0.22)
            except Exception:
                pass

            screen_w = overlay.winfo_screenwidth()
            screen_h = overlay.winfo_screenheight()
            overlay.geometry(f"{screen_w}x{screen_h}+0+0")
            overlay.configure(bg="black")

            canvas = ttk.Canvas(overlay, bg="black", highlightthickness=0)
            canvas.pack(fill=tk.BOTH, expand=True)

            is_region = len(value) >= 4
            if is_region:
                x, y, w, h = int(value[0]), int(value[1]), max(1, int(value[2])), max(1, int(value[3]))
                x2, y2 = x + w, y + h
                color = "#00ff87"
                canvas.create_rectangle(x, y, x2, y2, outline=color, width=3)
                text = f"{label}: ({x}, {y}, {w}, {h})"
                tx = max(10, min(screen_w - 10, x + 6))
                ty = max(24, min(screen_h - 10, y - 10))
                text_id = canvas.create_text(
                    tx,
                    ty,
                    text=text,
                    anchor="sw",
                    fill=color,
                    font=("Segoe UI", 13, "bold")
                )
                bbox = canvas.bbox(text_id)
                if bbox:
                    pad = 5
                    bg = canvas.create_rectangle(
                        bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad,
                        fill="#000000", outline=color, width=1
                    )
                    canvas.tag_lower(bg, text_id)
            else:
                x, y = int(value[0]), int(value[1])
                color = "#ffcc00"
                radius = 11
                canvas.create_oval(x - radius, y - radius, x + radius, y + radius, outline=color, width=3)
                canvas.create_line(x - 24, y, x + 24, y, fill=color, width=2)
                canvas.create_line(x, y - 24, x, y + 24, fill=color, width=2)
                text = f"{label}: ({x}, {y})"
                tx = max(10, min(screen_w - 10, x + 20))
                ty = max(24, min(screen_h - 10, y - 18))
                text_id = canvas.create_text(
                    tx,
                    ty,
                    text=text,
                    anchor="sw",
                    fill=color,
                    font=("Segoe UI", 13, "bold")
                )
                bbox = canvas.bbox(text_id)
                if bbox:
                    pad = 5
                    bg = canvas.create_rectangle(
                        bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad,
                        fill="#000000", outline=color, width=1
                    )
                    canvas.tag_lower(bg, text_id)

            def _close_overlay(_evt=None):
                self._overlay_window = None
                try:
                    overlay.destroy()
                except Exception:
                    pass

            overlay.bind("<Escape>", _close_overlay)
            overlay.bind("<Button-1>", _close_overlay)
            overlay.after(max(600, int(duration_ms)), _close_overlay)
            overlay.focus_force()
            self._overlay_window = overlay
        except Exception as e:
            try:
                print(f"[CalibrationManager] Failed to render overlay: {e}")
            except Exception:
                pass

    def _render_calibration_overlay_many(self, root, items, duration_ms=2500):
        try:
            valid_items = []
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    value = item.get("value")
                    if not isinstance(value, (list, tuple)) or len(value) < 2:
                        continue
                    label = str(item.get("label", item.get("key", "Calibration")))
                    valid_items.append({"label": label, "value": value})

            if not valid_items:
                return

            self._destroy_overlay()
            overlay = ttk.Toplevel(root)
            overlay.overrideredirect(True)
            overlay.attributes("-topmost", True)
            try:
                overlay.attributes("-alpha", 0.20)
            except Exception:
                pass

            screen_w = overlay.winfo_screenwidth()
            screen_h = overlay.winfo_screenheight()
            overlay.geometry(f"{screen_w}x{screen_h}+0+0")
            overlay.configure(bg="black")

            canvas = ttk.Canvas(overlay, bg="black", highlightthickness=0)
            canvas.pack(fill=tk.BOTH, expand=True)

            title_id = canvas.create_text(
                20, 20,
                text="Fishing Calibrations (all values)",
                anchor="nw",
                fill="#ffffff",
                font=("Segoe UI", 15, "bold")
            )
            title_bbox = canvas.bbox(title_id)
            if title_bbox:
                canvas.create_rectangle(
                    title_bbox[0] - 6, title_bbox[1] - 4, title_bbox[2] + 6, title_bbox[3] + 4,
                    fill="#111111", outline="#dddddd", width=1
                )
                canvas.tag_raise(title_id)

            colors = ["#ffcc00", "#00ff87", "#66b3ff", "#ff77aa", "#c2ff4d", "#ff9f40", "#b794f4"]
            for idx, item in enumerate(valid_items):
                label = item["label"]
                value = item["value"]
                color = colors[idx % len(colors)]
                is_region = len(value) >= 4

                if is_region:
                    x = int(value[0])
                    y = int(value[1])
                    w = max(1, int(value[2]))
                    h = max(1, int(value[3]))
                    x2, y2 = x + w, y + h
                    canvas.create_rectangle(x, y, x2, y2, outline=color, width=3)
                    text = f"{label}: ({x}, {y}, {w}, {h})"
                    tx = max(10, min(screen_w - 10, x + 6))
                    ty = max(24, min(screen_h - 10, y - 10))
                else:
                    x = int(value[0])
                    y = int(value[1])
                    radius = 10
                    canvas.create_oval(x - radius, y - radius, x + radius, y + radius, outline=color, width=3)
                    canvas.create_line(x - 22, y, x + 22, y, fill=color, width=2)
                    canvas.create_line(x, y - 22, x, y + 22, fill=color, width=2)
                    text = f"{label}: ({x}, {y})"
                    tx = max(10, min(screen_w - 10, x + 18))
                    ty = max(24, min(screen_h - 10, y - 16))

                text_id = canvas.create_text(
                    tx,
                    ty,
                    text=text,
                    anchor="sw",
                    fill=color,
                    font=("Segoe UI", 12, "bold")
                )
                bbox = canvas.bbox(text_id)
                if bbox:
                    bg = canvas.create_rectangle(
                        bbox[0] - 4, bbox[1] - 3, bbox[2] + 4, bbox[3] + 3,
                        fill="#000000", outline=color, width=1
                    )
                    canvas.tag_lower(bg, text_id)

            def _close_overlay(_evt=None):
                self._overlay_window = None
                try:
                    overlay.destroy()
                except Exception:
                    pass

            overlay.bind("<Escape>", _close_overlay)
            overlay.bind("<Button-1>", _close_overlay)
            overlay.after(max(700, int(duration_ms)), _close_overlay)
            overlay.focus_force()
            self._overlay_window = overlay
        except Exception as e:
            try:
                print(f"[CalibrationManager] Failed to render multi overlay: {e}")
            except Exception:
                pass

    def _tk_loop(self):
        try:
            import sys as _sys
            if getattr(_sys, 'frozen', False) or getattr(_sys, '__compiled__', False):
                try:
                    _base = _sys._MEIPASS if hasattr(_sys, '_MEIPASS') else os.path.dirname(_sys.executable)
                    for _sub in os.listdir(_base):
                        _full = os.path.join(_base, _sub)
                        if os.path.isdir(_full):
                            _low = _sub.lower()
                            if _low.startswith("tcl") and "TCL_LIBRARY" not in os.environ:
                                os.environ["TCL_LIBRARY"] = _full
                            elif _low.startswith("tk") and "TK_LIBRARY" not in os.environ:
                                os.environ["TK_LIBRARY"] = _full
                except Exception:
                    pass

            root = tk.Tk()
            root.withdraw()
        except Exception as e:
            print(f"[CalibrationManager] FATAL: Failed to create tkinter root: {e}")
            traceback.print_exc()
            return

        def poll():
            try:
                req = self._queue.get_nowait()
                action = req.get("action", "calibrate")
                config_key = req.get("key")

                if action == "display_many":
                    duration_ms = req.get("duration_ms", 2500)
                    items = req.get("items", [])
                    self._render_calibration_overlay_many(root, items, duration_ms=duration_ms)
                    root.after(100, poll)
                    return

                if action == "display":
                    if not config_key:
                        root.after(100, poll)
                        return
                    label = req.get("label", str(config_key))
                    duration_ms = req.get("duration_ms", 2500)
                    value = None
                    try:
                        if self._tracker and hasattr(self._tracker, "config"):
                            value = self._tracker.config.get(config_key)
                    except Exception:
                        value = None
                    self._render_calibration_overlay(root, value, label, duration_ms=duration_ms)
                    root.after(100, poll)
                    return

                if not config_key:
                    root.after(100, poll)
                    return
                window_type = req["type"]

                print(f"[CalibrationManager] Opening snipping widget for '{config_key}'")

                if self._window is not None:
                    try: self._window.hide()
                    except: pass

                def on_snip(region):
                    if window_type == "point":
                        value = [region[0], region[1]]
                    else:
                        value = [region[0], region[1], region[2], region[3]]

                    _is_virtual = config_key.startswith("egg_click_failsafe_")

                    if not _is_virtual and self._tracker and hasattr(self._tracker, 'config'):
                        self._tracker.config[config_key] = value
                        if self._save_fn:
                            self._save_fn(self._tracker.config)

                    if self._window is not None:
                        try: self._window.show()
                        except: pass

                    if self._emit_fn:
                        self._emit_fn({"key": config_key, "value": value})

                try:
                    snipper = SnippingWidget(root, config_key=config_key, callback=on_snip)
                    snipper.start()
                except Exception as e:
                    print(f"[CalibrationManager] Failed to create snipping window: {e}")
                    traceback.print_exc()
                    if self._window is not None:
                        try: self._window.show()
                        except: pass

            except queue.Empty:
                pass
            except Exception as e:
                print(f"[CalibrationManager] Unexpected error in poll: {e}")
                traceback.print_exc()

            root.after(100, poll)

        root.after(100, poll)
        root.mainloop()

def apply_headers(url: str) -> dict:
    headers = {}
    if BETA_AUTH_URL in url:
        headers["x-api-key"] = BETA_AUTH_KEY
    return headers

BETA_AUTH_URL = "https://authenciation-test.vercel.app/api"
BETA_AUTH_KEY = "betareleaseauthhello_thisgonnabeimplementinfuturelol"

class ActionScheduler:
    def __init__(self, owner, worker_name="ActionScheduler"):
        self.owner = owner
        self._pq = queue.PriorityQueue()
        self._counter = itertools.count()
        self._running = True
        self._action_lock = threading.RLock()
        self._action_active = threading.Event()
        self._transition_lock = threading.Lock()
        self._paused = False
        self._worker_thread = threading.Thread(target=self._worker, name=worker_name, daemon=True)
        self._worker_thread.start()

    def enqueue_action(self, fn, name=None, priority=5, block=False, timeout=None):
        idx = next(self._counter)
        qname = name or f"action-{idx}"
        with self._transition_lock:
            self._pq.put((priority, idx, qname, fn))
        if block:
            start = time.time()
            while True:
                with self._action_lock:
                    pass
                if timeout is not None and (time.time() - start) > timeout:
                    break
                time.sleep(0.08)
            return True
        return True

    def cancel_pending(self):
        with self._transition_lock:
            with self._pq.mutex:
                self._pq.queue.clear()

    def cancel_pending_and_wait(self):
        with self._transition_lock:
            self._paused = True
            with self._pq.mutex:
                self._pq.queue.clear()
        if threading.current_thread() is self._worker_thread:
            with self._transition_lock:
                with self._pq.mutex:
                    self._pq.queue.clear()
                self._paused = False
            return
        with self._action_lock:
            pass
        with self._transition_lock:
            with self._pq.mutex:
                self._pq.queue.clear()
            self._paused = False

    def _worker(self):
        while self._running:
            try:
                with self._transition_lock:
                    if self._paused:
                        fn = None
                    else:
                        try:
                            priority, idx, name, fn = self._pq.get_nowait()
                        except queue.Empty:
                            fn = None
                        if fn is not None:
                            self._action_active.set()
                            self._action_lock.acquire()
                if fn is None:
                    time.sleep(0.05)
                    continue
                try:
                    fn()
                except Exception:
                    try:
                        self.owner.error_logging(
                            sys.exc_info(),
                            f"Error executing scheduled action {name}"
                        )
                    except Exception:
                        pass
                finally:
                    self._action_lock.release()
                    self._action_active.clear()
            except Exception:
                self._action_active.clear()
    def stop(self):
        self._running = False
        try:
            while not self._pq.empty():
                self._pq.get_nowait()
        except Exception:
            pass

from pathlib import Path
from base64 import b64decode
from gzip import decompress
#PATH PATCHER made by NadirRift, Original code can be found https://github.com/hybolic/Openteab/blob/e1abb23bc632dedf057d01f2a4996e229b688ed3/biome_tracker/fishing.py#L76-L81
#   if Path.exists("paths/FISHING_PATH.JSON"):
#       with open("paths/FISHING_PATH.JSON") as file:
#           WALK_TO_FISH_EVENTS = json.load(file)
#   if Path.exists("paths/SELL_FISH.JSON"):
#       with open("paths/SELL_FISH.JSON") as file:
#           WALK_TO_SELL_FISH_EVENTS = json.load(file)
#It would at override values for pathing on script load, this new version is done on "Start/F1" and will reload only when it is restarted (stopped/f2 or closed)
# https://github.com/hybolic/Openteab/tree/Coteab-Python-Standalone/biome_tracker/fishing.py#L145-L154
# ^ if that doesn't redirect to the correct location it can be found just below def load_fishing_config() in fishing.py around line #144
#adapted to be a runtime and compression friendly addition for Coteab v2.2.2 with developer enviorment friendly checks to redirect to correct folder
def LoadPathFile(file_name:str, default:list[dict[str, any]]):
    print(f"[NADIRS PATH PATCHER] attempting to load ~/path_patches/{file_name}.path_patch")

    if getattr(sys, "frozen", False): #this runs when project is compiled
        file_r = Path(f"{Path(sys.executable).parent}/path_patches/{file_name}.path_patch")
    else: #this runs when in project is not compiled
        file_r = Path(f"{Path(__file__).parent.parent}/path_patches/{file_name}.path_patch")

    if file_r.exists():
        print("[NADIRS PATH PATCHER] PATH PATCH FOUND!")
        with open(file_r, "rb") as file:
            file_data = file.read()
            temp = file_data.decode("utf-8","ignore").strip() #decode data int utf-8 to check for uncompressed json
            data = file_data #we set the default of data to file_data unless we change it below

            #check if file isn't compressed
            if not (temp.startswith("[{") and temp.endswith("]}")):
                print("[NADIRS PATH PATCHER] Path is Compressed, Attempting to decompress")
                try:
                    data = decompress(b64decode(file_data)) #decompress file
                except Exception:
                    print("[NADIRS PATH PATCHER] failed, falling back to json.loads!")
                    data = file_data #fallback to basic file data on error incase something was missed

            try:
                output = json.loads(data) #load data whether its compressed or not
                print("[NADIRS PATH PATCHER] SUCCESS!")
                return output
            except (json.JSONDecodeError, UnicodeDecodeError):
                    print("[NADIRS PATH PATCHER] failed to pass json, returning Default!")
                    pass #if there's any error in loading the json we just fallback to the original
    return default #RETURN THE DEFAULT VARIABLE

