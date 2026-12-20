"""
ubx_preset_frame.py

UBX Configuration frame for preset and user-defined commands

Created on 22 Dec 2020

:author: semuadmin (Steve Smith)
:copyright: 2020 semuadmin
:license: BSD 3-Clause
"""

import logging
from tkinter import (
    EW,
    HORIZONTAL,
    LEFT,
    NE,
    NSEW,
    VERTICAL,
    Button,
    E,
    Entry,
    Frame,
    Label,
    Listbox,
    N,
    S,
    Scrollbar,
    StringVar,
    Tk,
    W,
)

from pyubx2 import UBXMessage

from pygpsclient.confirm_box import ConfirmBox
from pygpsclient.globals import (
    CLICK_CURSOR,
    CONFIRM,
    DLGACTION,
    DLGACTIONCONFIRM,
    ERRCOL,
    OKCOL,
    UBX_PRESET,
    _,
)

CANCELLED = 0
CONFIRMED = 1
NOMINAL = 2
UBXPRESETREGEX = r"^(?:(?:[^,]+,){3}\s?[0-2],?)+$"


class UBX_PRESET_Frame(Frame):
    """
    UBX Preset and User-defined configuration command panel.
    """

    def __init__(self, app: Tk, parent: Frame, *args, **kwargs):
        """
        Constructor.

        :param Tk app: reference to main tkinter application
        :param Frame parent: reference to parent frame (config-dialog)
        :param args: optional args to pass to Frame parent class
        :param kwargs: optional kwargs to pass to Frame parent class
        """

        self.__app = app  # Reference to main application class
        self.logger = logging.getLogger(__name__)
        self.__container = parent

        super().__init__(parent.container, *args, **kwargs)

        self._preset_command = None
        self._configfile = None
        self._command = StringVar()
        self._confirm = False
        self._body()
        self._do_layout()
        self._attach_events()
        self.reset()

    def _body(self):
        """
        Set up frame and widgets.
        """

        self._lbl_command = Label(
            self,
            text="Command",
        )
        self._ent_command = Entry(
            self,
            textvariable=self._command,
            relief="sunken",
            width=40,
        )
        self._lbl_presets = Label(
            self, text=_("Preset UBX Configuration Commands"), anchor=W
        )
        self._lbx_preset = Listbox(
            self,
            border=2,
            relief="sunken",
            height=10,
            width=40,
            justify=LEFT,
            exportselection=False,
        )
        self._scr_presetv = Scrollbar(self, orient=VERTICAL)
        self._scr_preseth = Scrollbar(self, orient=HORIZONTAL)
        self._lbx_preset["yscrollcommand"] = self._scr_presetv.set
        self._lbx_preset["xscrollcommand"] = self._scr_preseth.set
        self._scr_presetv["command"] = self._lbx_preset.yview
        self._scr_preseth["command"] = self._lbx_preset.xview
        self._lbl_send_command = Label(self, image=self.__container.img_none)
        self._btn_send_command = Button(
            self,
            image=self.__container.img_send,
            width=50,
            command=self._on_send_preset,
            cursor=CLICK_CURSOR,
        )

    def _do_layout(self):
        """
        Layout widgets.
        """

        self._lbl_presets.grid(column=0, row=0, columnspan=5, sticky=EW)
        self._lbl_command.grid(column=0, row=1, sticky=W)
        self._ent_command.grid(column=1, row=1, columnspan=4, sticky=EW)
        self._lbx_preset.grid(column=0, row=2, columnspan=2, sticky=NSEW)
        self._scr_presetv.grid(column=2, row=2, sticky=(N, S, E))
        self._scr_preseth.grid(column=0, row=3, columnspan=2, sticky=EW)
        self._btn_send_command.grid(column=3, row=2, ipadx=3, ipady=3, sticky=NE)
        self._lbl_send_command.grid(column=4, row=2, ipadx=3, ipady=3, sticky=NE)

    def _attach_events(self):
        """
        Bind listbox selection events.
        """

        self._lbx_preset.bind("<<ListboxSelect>>", self._on_select_preset)

    def reset(self):
        """
        Reset panel - load user-defined presets if there are any.
        """

        self.__app.configuration.init_presets("ubx")
        for i, preset in enumerate(self.__app.configuration.get("ubxpresets_l")):
            self._lbx_preset.insert(i, preset)
        self._command.set("")
        self._confirm = False

    def _on_select_preset(self, *args, **kwargs):  # pylint: disable=unused-argument
        """
        Preset command has been selected.
        """

        cmd = self._lbx_preset.get(self._lbx_preset.curselection())
        self._confirm = CONFIRM in cmd
        self._command.set(cmd[cmd.find(",", 1) + 1 :].strip())

    def _on_send_preset(self, *args, **kwargs):  # pylint: disable=unused-argument
        """
        Preset command send button has been clicked.
        """

        self._preset_command = self._command.get()

        status = CONFIRMED
        confids = ("MON-VER", "ACK-ACK")
        try:
            confids = ("MON-VER", "ACK-ACK", "ACK-NAK")
            if self._confirm:
                if ConfirmBox(self, DLGACTION, DLGACTIONCONFIRM).show():
                    self._format_preset(self._preset_command)
                    status = CONFIRMED
                else:
                    status = CANCELLED
            else:
                self._format_preset(self._preset_command)
                status = CONFIRMED

            if status == CONFIRMED:
                self._lbl_send_command["image"] = self.__container.img_pending
                self.__container.set_status_label(_("Command(s) sent"))
                for msgid in confids:
                    self.__container.set_pending(msgid, UBX_PRESET)
            elif status == CANCELLED:
                self.__container.set_status_label(_("Command(s) cancelled"))
            elif status == NOMINAL:
                self.__container.set_status_label(_("Command(s) sent, no results"))

        except Exception as err:  # pylint: disable=broad-except
            self.__container.set_status_label(f"Error {err}", ERRCOL)
            self._lbl_send_command["image"] = self.__container.img_warn

    def _format_preset(self, command: str):
        """
        Format user-defined command(s).

        This could result in any number of errors if the
        uxbpresets file contains garbage, so there's a broad
        catch-all-exceptions in the calling routine.

        :param str command: user defined message constructor(s)
        """

        try:
            msgs = []
            seg = command.split(",")
            for i in range(0, len(seg), 4):
                ubx_class = seg[i].strip()
                ubx_id = seg[i + 1].strip()
                payload = seg[i + 2].strip()
                mode = int(seg[i + 3].rstrip("\r\n"))
                if payload != "":
                    payload = bytes(bytearray.fromhex(payload))
                    msg = UBXMessage(ubx_class, ubx_id, mode, payload=payload)
                else:
                    msg = UBXMessage(ubx_class, ubx_id, mode)
                msgs.append(msg)
            self.__container.send_command(msgs)
        except Exception as err:  # pylint: disable=broad-except
            self.__container.set_status_label(_("Error") + str(err), ERRCOL)
            self._lbl_send_command["image"] = self.__container.img_warn

    def update_status(self, msg: UBXMessage):
        """
        Update pending confirmation status.

        :param UBXMessage msg: UBX config message
        """

        if msg.identity in ("ACK-ACK", "MON-VER"):
            self._lbl_send_command["image"] = self.__container.img_confirmed
            self.__container.set_status_label(
                _("Preset command(s) acknowledged"), OKCOL
            )
        elif msg.identity == "ACK-NAK":
            self._lbl_send_command["image"] = self.__container.img_warn
            self.__container.set_status_label(_("Preset command(s) rejected"), ERRCOL)
