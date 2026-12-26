
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button


class CameraSettingsScreen(Screen):

    def __init__(self, on_back=None, **kwargs):
        super().__init__(**kwargs)

        self.on_back = on_back

        layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        title = Label(
            text="CAMERA SETTINGS",
            font_size="26sp",
            bold=True,
            size_hint=(1, 0.15)
        )

        description = Label(
            text=(
                "Configure your camera source and "
                "ESP32-CAM local Wi-Fi connection here.\n\n"
                "Connection settings will be added "
                "in the next development step."
            ),
            font_size="16sp",
            halign="center",
            valign="middle",
            size_hint=(1, 0.65)
        )

        back_button = Button(
            text="BACK TO MAIN SCREEN",
            size_hint=(1, 0.12)
        )

        back_button.bind(
            on_press=self.go_back
        )

        layout.add_widget(title)
        layout.add_widget(description)
        layout.add_widget(back_button)

        self.add_widget(layout)

    def go_back(self, instance):
        if self.on_back:
            self.on_back()
