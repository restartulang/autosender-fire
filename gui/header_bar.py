import customtkinter as ctk
import os
from PIL import Image
from datetime import datetime, timezone, timedelta
from core.ntp_sync import NTPState, NTPStatus
import config

class HeaderBar(ctk.CTkFrame):
    def __init__(self, master, ntp_manager, toggle_sidebar_cmd=None, **kwargs):
        super().__init__(
            master, 
            fg_color="#ffffff", 
            border_width=1, 
            border_color="#e2e8f0", 
            corner_radius=0, 
            **kwargs
        )
        self.ntp_manager = ntp_manager
        self.toggle_sidebar_cmd = toggle_sidebar_cmd
        
        # ── Left Side ─────────────────────────────────────────────
        left_frame = ctk.CTkFrame(self, fg_color="transparent")
        left_frame.pack(side="left", fill="y", padx=16, pady=8)
        
        if self.toggle_sidebar_cmd:
            btn_menu = ctk.CTkButton(
                left_frame, text="≡", width=36, height=36,
                fg_color="transparent", text_color="#23558A",
                hover_color="#e2e8f0",
                font=ctk.CTkFont(size=28),
                command=self.toggle_sidebar_cmd,
                corner_radius=8
            )
            btn_menu.pack(side="left", padx=(0, 12))
        
        identity = ctk.CTkFrame(left_frame, fg_color="transparent")
        identity.pack(side="left")
        title_label = ctk.CTkLabel(
            identity, text="Autosender",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color="#23558A"
        )
        title_label.pack(anchor="w")
        station_label = ctk.CTkLabel(
            identity, text=config.STATION_NAME,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#435361"
        )
        station_label.pack(anchor="w")
        
        # ── Right Side ────────────────────────────────────────────
        right_frame = ctk.CTkFrame(self, fg_color="transparent")
        right_frame.pack(side="right", fill="y", padx=24, pady=8)
        
        self.date_lbl = ctk.CTkLabel(right_frame, text="", height=20, font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#435361")
        self.date_lbl.pack(side="top", anchor="w", pady=(0, 4))

        # NTP & Clocks Container (unified box)
        info_container = ctk.CTkFrame(
            right_frame, fg_color="#F8FAFC", border_width=1, border_color="#CBD5E1", corner_radius=8
        )
        info_container.pack(side="left", padx=(0, 18))

        # Left inside box: NTP Status
        status_col = ctk.CTkFrame(info_container, fg_color="transparent")
        status_col.pack(side="left", padx=(14, 12), pady=6)

        self.ntp_frame = ctk.CTkFrame(status_col, fg_color="transparent")
        self.ntp_frame.pack(anchor="w")
        self.ntp_icon = ctk.CTkLabel(self.ntp_frame, text="↻", font=ctk.CTkFont(size=14, weight="bold"), text_color="#006a61")
        self.ntp_icon.pack(side="left", padx=(0, 4))
        self.ntp_lbl = ctk.CTkLabel(self.ntp_frame, text="NTP menunggu", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#435361")
        self.ntp_lbl.pack(side="left")

        # Divider 1 (NTP | WIT)
        ctk.CTkFrame(info_container, width=2, height=34, fg_color="#CBD5E1").pack(side="left", pady=6)

        # WIT Clock
        wit_col = ctk.CTkFrame(info_container, fg_color="transparent")
        wit_col.pack(side="left", padx=(12, 12), pady=6)
        ctk.CTkLabel(wit_col, text="WIT", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#435361").pack(anchor="center")
        self.wit_clock = ctk.CTkLabel(wit_col, text="--:--:--", font=ctk.CTkFont(family="Consolas", size=20, weight="bold"), text_color="#1D2C3B")
        self.wit_clock.pack(anchor="center")

        # Divider 2 (WIT | UTC)
        ctk.CTkFrame(info_container, width=2, height=34, fg_color="#CBD5E1").pack(side="left", pady=6)

        # UTC Clock
        utc_col = ctk.CTkFrame(info_container, fg_color="transparent")
        utc_col.pack(side="left", padx=(12, 14), pady=6)
        ctk.CTkLabel(utc_col, text="UTC", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#23558A").pack(anchor="center")
        self.utc_clock = ctk.CTkLabel(utc_col, text="--:--:--", font=ctk.CTkFont(family="Consolas", size=20, weight="bold"), text_color="#23558A")
        self.utc_clock.pack(anchor="center")
        
        # Icons separator
        separator_right = ctk.CTkFrame(right_frame, width=2, height=28, fg_color="#cbd5e1")
        separator_right.pack(side="left", padx=(0, 16))
        
        # Icon buttons
        icons_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        icons_frame.pack(side="left")
        
        try:
            from utils.path_helper import load_svg_icon
            icon_key = load_svg_icon("assets/icons/pengaturan.svg", size=(18, 18))
            icon_user = load_svg_icon("assets/icons/support.svg", size=(18, 18))
            icons_data = [(icon_key, self._ganti_credentials), (icon_user, self._show_user_manual)]
        except Exception as e:
            import logging
            logging.error(f"Failed to load icons: {e}")
            icons_data = []
            
        for img, cmd in icons_data:
            b = ctk.CTkButton(
                icons_frame, text="", image=img, width=32, height=32,
                fg_color="transparent", hover_color="#F1F4F7",
                command=cmd, corner_radius=16
            )
            b.pack(side="left", padx=4)
        
        self.update_clocks()
    
    def _ganti_credentials(self):
        from gui.setup_dialog import SetupDialog
        from core.sender import SenderFactory
        SetupDialog(self.master, SenderFactory)
        
    def _show_user_manual(self):
        from gui.user_manual_modal import UserManualModal
        UserManualModal(self.master)
    
    def update_clocks(self):
        try:
            accurate_utc = self.ntp_manager.get_accurate_utc()
            wit_time = accurate_utc + timedelta(hours=config.TIMEZONE_OFFSET_H)
            
            self.wit_clock.configure(text=wit_time.strftime("%H:%M:%S"))
            self.utc_clock.configure(text=accurate_utc.strftime("%H:%M:%S"))
            
            day_names = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
            month_names = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
            
            day_idx = accurate_utc.weekday()
            day_name = day_names[day_idx]
            month_name = month_names[accurate_utc.month]
            
            date_str = f"{day_name}, {accurate_utc.day:02d} {month_name} {accurate_utc.year}"
            self.date_lbl.configure(text=date_str)
        except Exception:
            pass
        self.after(1000, self.update_clocks)
    
    def update_ntp_status(self, state: NTPState):
        if state.status == NTPStatus.SYNCED:
            self.ntp_icon.configure(text_color="#006a61")
            self.ntp_lbl.configure(text="NTP tersinkron")
        elif state.status == NTPStatus.HOLD:
            self.ntp_icon.configure(text_color="#ba1a1a")
            self.ntp_lbl.configure(text="NTP ERROR")
        else:
            self.ntp_icon.configure(text_color="#936100")
            self.ntp_lbl.configure(text="Sinkronisasi…")
