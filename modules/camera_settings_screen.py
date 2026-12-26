
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle


class CameraSettingsScreen(Screen):

    def __init__(
        self,
        on_back=None,
        on_source_change=None,
        current_source="phone",
        **kwargs
    ):
        super().__init__(**kwargs)

        self.on_back = on_back
        self.on_source_change = on_source_change
        self.current_source = current_source

        layout = BoxLayout(
            orientation="vertical",
            padding=[dp(20), dp(24), dp(20), dp(20)],
            spacing=dp(16)
        )

        with layout.canvas.before:
            Color(0.035, 0.065, 0.105, 1)
            self.background = Rectangle(
                pos=layout.pos,
                size=layout.size
            )

        layout.bind(
            pos=self.update_background,
            size=self.update_background
        )

        header = Label(
            text="[b]CAMERA SETTINGS[/b]",
            markup=True,
            font_size="24sp",
            color=(0.90, 0.96, 0.98, 1),
            size_hint=(1, None),
            height=dp(48),
            halign="left",
            valign="middle"
        )
        header.bind(size=header.setter("text_size"))

        subtitle = Label(
            text="Configure your camera input",
            font_size="14sp",
            color=(0.58, 0.69, 0.78, 1),
            size_hint=(1, None),
            height=dp(30),
            halign="left",
            valign="middle"
        )
        subtitle.bind(size=subtitle.setter("text_size"))

        source_label = Label(
            text="[b]CAMERA SOURCE[/b]",
            markup=True,
            font_size="16sp",
            color=(0.82, 0.90, 0.94, 1),
            size_hint=(1, None),
            height=dp(38),
            halign="left",
            valign="middle"
        )
        source_label.bind(size=source_label.setter("text_size"))

        self.phone_button = Button(
            text="PHONE CAMERA",
            font_size="17sp",
            bold=True,
            size_hint=(1, None),
            height=dp(88),
            background_normal="",
            background_color=(0.05, 0.43, 0.40, 1),
            color=(1, 1, 1, 1)
        )
        self.phone_button.bind(
            on_press=lambda instance: self.select_source("phone")
        )

        self.esp32_button = Button(
            text="ESP32-CAM",
            font_size="17sp",
            bold=True,
            size_hint=(1, None),
            height=dp(88),
            background_normal="",
            background_color=(0.12, 0.17, 0.24, 1),
            color=(0.82, 0.88, 0.93, 1)
        )
        self.esp32_button.bind(
            on_press=lambda instance: self.select_source("esp32")
        )

        self.source_status = Label(
            text="Phone Camera is currently selected.",
            font_size="14sp",
            color=(0.48, 0.88, 0.78, 1),
            halign="center",
            valign="middle",
            size_hint=(1, 1)
        )

        back_button = Button(
            text="BACK TO MAIN SCREEN",
            font_size="14sp",
            bold=True,
            size_hint=(1, None),
            height=dp(52),
            background_normal="",
            background_color=(0.10, 0.20, 0.29, 1),
            color=(0.90, 0.95, 0.98, 1)
        )
        back_button.bind(on_press=self.go_back)

        layout.add_widget(header)
        layout.add_widget(subtitle)
        layout.add_widget(source_label)
        layout.add_widget(self.phone_button)
        layout.add_widget(self.esp32_button)
        layout.add_widget(self.source_status)
        layout.add_widget(back_button)

        self.add_widget(layout)

        self.update_source_buttons()

    def update_background(self, layout, *args):
        self.background.pos = layout.pos
        self.background.size = layout.size

    def update_source_buttons(self):
        if self.current_source == "phone":
            self.phone_button.background_color = (
                0.05, 0.43, 0.40, 1
            )
            self.esp32_button.background_color = (
                0.12, 0.17, 0.24, 1
            )
        else:
            self.esp32_button.background_color = (
                0.05, 0.43, 0.40, 1
            )
            self.phone_button.background_color = (
                0.12, 0.17, 0.24, 1
            )

    def select_source(self, requested_source):

        if requested_source == self.current_source:
            return

        if self.on_source_change:
            accepted, message = self.on_source_change(
                requested_source
            )

            self.source_status.text = message

            if accepted:
                self.current_source = requested_source

            self.update_source_buttons()

    def go_back(self, instance):
        if self.on_back:
            self.on_back()
