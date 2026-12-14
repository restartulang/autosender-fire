import customtkinter as ctk
import threading
from database import db_manager as db

class DashboardCards(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.grid_columnconfigure(0, weight=1, uniform="summary")
        self.grid_columnconfigure(1, weight=1, uniform="summary")
        self.grid_columnconfigure(2, weight=1, uniform="summary")
        self.grid_rowconfigure(0, weight=0)
        
        from utils.path_helper import load_svg_icon
        
        self.img_antri = load_svg_icon("assets/icons/antri.svg", size=(18, 18))
        self.img_berhasil = load_svg_icon("assets/icons/berhasil.svg", size=(18, 18))
        self.img_gagal = load_svg_icon("assets/icons/gagal.svg", size=(18, 18))

        self.card_antri = self._create_card(0, "Sedang antre", 
                                            num_color="#1D2C3B", 
                                            icon_bg="#E5EDF5", 
                                            icon_image=self.img_antri)
        
        self.card_berhasil = self._create_card(1, "Berhasil", 
                                               num_color="#006a61", 
                                               icon_bg="#DAEEE7", 
                                               icon_image=self.img_berhasil)
        
        self.card_gagal = self._create_card(2, "Gagal", 
                                            num_color="#ba1a1a", 
                                            icon_bg="#F7E4E1", 
                                            icon_image=self.img_gagal)

        self.current_date = None
        self.refresh()
        self._start_periodic_refresh()

    def _start_periodic_refresh(self):
        self.refresh()
        self.after(5000, self._start_periodic_refresh)

    def _create_card(self, col, title, num_color, icon_bg, icon_image):
        card = ctk.CTkFrame(self, fg_color="white", border_color="#e2e8f0",
                            border_width=1, corner_radius=10, height=70)
        card.grid(row=0, column=col, sticky="ew", padx=(0, 12) if col < 2 else 0)
        card.pack_propagate(False)
        icon = ctk.CTkLabel(card, text="", image=icon_image, fg_color=icon_bg,
                            width=34, height=34, corner_radius=8)
        icon.pack(side="left", padx=(16, 10))
        ctk.CTkLabel(card, text=title, text_color="#435361",
                     font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold")).pack(side="left")
        value_label = ctk.CTkLabel(card, text="0", text_color=num_color,
                                   font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"))
        value_label.pack(side="right", padx=16)
        return value_label

    def refresh(self, date_str="NO_CHANGE"):
        if date_str != "NO_CHANGE":
            self.current_date = date_str
            
        def _fetch():
            try:
                counts = db.get_dashboard_counts(self.current_date)
                self.after(0, lambda: self._update_labels(counts))
            except Exception as e:
                pass
        threading.Thread(target=_fetch, daemon=True).start()

    def _update_labels(self, counts):
        self.card_antri.configure(text=str(counts.get('antri', 0)))
        self.card_berhasil.configure(text=str(counts.get('berhasil', 0)))
        self.card_gagal.configure(text=str(counts.get('gagal_batal', 0)))
