
import os, sys, json, time, threading, traceback
from pathlib import Path
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp

BASE = Path(__file__).resolve().parent
os.chdir(BASE); sys.path.insert(0, str(BASE))

class OTCApp(App):
    def build(self):
        self.title = "OTC Live AI"
        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        self.status = Label(text="Starting...", size_hint_y=None, height=dp(55),
                            halign="left", valign="middle")
        self.status.bind(size=lambda *_: setattr(self.status, "text_size", self.status.size))
        root.add_widget(self.status)
        b = Button(text="Refresh", size_hint_y=None, height=dp(48))
        b.bind(on_press=lambda *_: self.update_ui())
        root.add_widget(b)
        self.body = Label(text="", halign="left", valign="top", size_hint_y=None)
        self.body.bind(texture_size=lambda *_: setattr(self.body, "height",
                                                       max(dp(300), self.body.texture_size[1])))
        scroll = ScrollView(); scroll.add_widget(self.body); root.add_widget(scroll)
        self.start_services()
        Clock.schedule_interval(lambda dt: self.update_ui(), 2)
        return root

    def start_services(self):
        def collector():
            try:
                import stream_all_v4
                stream_all_v4.main()
            except Exception:
                traceback.print_exc()
        def ai():
            try:
                import otc_live_ai_v4_live
                otc_live_ai_v4_live.main()
            except Exception:
                traceback.print_exc()
        threading.Thread(target=collector, daemon=True).start()
        time.sleep(1)
        threading.Thread(target=ai, daemon=True).start()

    def update_ui(self):
        f = BASE/"data"/"ai_live_state.json"
        if not f.exists():
            self.status.text = "Waiting for OTC WebSocket..."
            self.body.text = "No live state yet. Keep the app open."
            return
        try:
            d=json.loads(f.read_text(encoding="utf-8"))
            s=d.get("stats",{})
            self.status.text = f"AI: {'READY' if d.get('model_ready') else 'WARM-UP'}   Samples: {d.get('training_samples',0)}   Entry: {'OPEN' if d.get('entry_window') else 'closed'}"
            lines=[f"Accuracy: {s.get('accuracy',0)}%   W:{s.get('wins',0)} L:{s.get('losses',0)} T:{s.get('ties',0)}",
                   f"Signals: {s.get('signals',0)}",""]
            for pair,r in sorted(d.get("signals",{}).items(),
                                 key=lambda kv: float(kv[1].get("probability",0)), reverse=True):
                lines.append(f"{pair}   {r.get('signal','NO TRADE')}   {r.get('probability',0)}%   {r.get('price','')}")
            self.body.text="\n".join(lines)
        except Exception as e:
            self.body.text=f"Reading live state...\n{e}"

if __name__ == "__main__":
    OTCApp().run()
