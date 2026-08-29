import os
import sys
import json
import time
import threading
import traceback
import asyncio
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp


BASE = Path(__file__).resolve().parent
os.chdir(BASE)
sys.path.insert(0, str(BASE))

DATA = BASE / "data"
DATA.mkdir(exist_ok=True)

CREDS = DATA / "credentials.json"


class OTCApp(App):

    def build(self):
        self.title = "OTC Live AI"

        root = BoxLayout(
            orientation="vertical",
            padding=dp(10),
            spacing=dp(7)
        )

        self.status = Label(
            text="OTC Live AI — Setup",
            size_hint_y=None,
            height=dp(45)
        )

        root.add_widget(self.status)

        self.email = TextInput(
            hint_text="Quotex email",
            multiline=False,
            password=False,
            size_hint_y=None,
            height=dp(46)
        )

        self.password = TextInput(
            hint_text="Quotex password",
            multiline=False,
            password=True,
            size_hint_y=None,
            height=dp(46)
        )

        root.add_widget(self.email)
        root.add_widget(self.password)

        self.start = Button(
            text="SAVE & START LIVE DATA",
            size_hint_y=None,
            height=dp(50)
        )

        self.start.bind(
            on_press=lambda *_: self.start_services()
        )

        root.add_widget(self.start)

        self.body = Label(
            text="No live data yet.",
            halign="left",
            valign="top",
            size_hint_y=None
        )

        self.body.bind(
            texture_size=lambda *_: setattr(
                self.body,
                "height",
                max(dp(350), self.body.texture_size[1])
            )
        )

        scroll = ScrollView()
        scroll.add_widget(self.body)

        root.add_widget(scroll)

        self.load_credentials()

        Clock.schedule_interval(
            lambda dt: self.update_ui(),
            2
        )

        return root

    def load_credentials(self):
        try:
            if CREDS.exists():
                data = json.loads(
                    CREDS.read_text(
                        encoding="utf-8"
                    )
                )

                self.email.text = data.get(
                    "email",
                    ""
                )

                self.password.text = data.get(
                    "password",
                    ""
                )

        except Exception:
            pass

    def save_credentials(self):

        data = {
            "email": self.email.text.strip(),
            "password": self.password.text
        }

        CREDS.write_text(
            json.dumps(data),
            encoding="utf-8"
        )

    def start_services(self):

        self.save_credentials()

        self.start.disabled = True

        self.status.text = (
            "Starting OTC WebSocket..."
        )

        def collector():

            try:

                import stream_all_v4

                asyncio.run(
                    stream_all_v4.main()
                )

            except Exception:

                traceback.print_exc()

        def ai():

            try:

                import otc_live_ai_v4_live

                otc_live_ai_v4_live.main()

            except Exception:

                traceback.print_exc()

        threading.Thread(
            target=collector,
            daemon=True
        ).start()

        time.sleep(1)

        threading.Thread(
            target=ai,
            daemon=True
        ).start()

    def update_ui(self):

        state_file = (
            DATA / "ai_live_state.json"
        )

        if not state_file.exists():
            return

        try:

            data = json.loads(
                state_file.read_text(
                    encoding="utf-8"
                )
            )

            stats = data.get(
                "stats",
                {}
            )

            self.status.text = (
                f"AI: "
                f"{'READY' if data.get('model_ready') else 'WARM-UP'}"
                f" | Samples: "
                f"{data.get('training_samples', 0)}"
            )

            lines = [

                f"Accuracy: "
                f"{stats.get('accuracy', 0)}%   "
                f"W:{stats.get('wins', 0)} "
                f"L:{stats.get('losses', 0)}",

                f"Signals: "
                f"{stats.get('signals', 0)}",

                ""
            ]

            signals = data.get(
                "signals",
                {}
            )

            for pair, result in sorted(
                signals.items(),
                key=lambda item:
                float(
                    item[1].get(
                        "probability",
                        0
                    )
                ),
                reverse=True
            ):

                lines.append(
                    f"{pair}  "
                    f"{result.get('signal', 'NO TRADE')}  "
                    f"{result.get('probability', 0)}%"
                )

            self.body.text = "\n".join(
                lines
            )

        except Exception as error:

            self.body.text = (
                f"Live state read error: "
                f"{error}"
            )


if __name__ == "__main__":
    OTCApp().run()
