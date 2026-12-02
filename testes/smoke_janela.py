
import sys, os
sys.path.insert(0, r"C:\Users\azure\Documents\GitHub\linkzapp")
import wx
from linkzapp.interface.janela import JanelaPrincipal
from linkzapp.provedores.voyager import ProvedorVoyager
from linkzapp.nucleo.eventos import Barramento

app = wx.App(False)
b = Barramento()
p = ProvedorVoyager(conta={"cookies": {}}, barramento=b, banco=None, pedir=lambda e, erro="": None)
j = JanelaPrincipal(p)
j.Show(True)
print("janela:", j.GetTitle(), "| fala motivo:", repr(j.fala.motivo or "(ok)"))

# trocar todas as abas (constrói cada painel):
import time
for i in range(len(j.abas.GetItems())):
    j.abas.SetSelection(i)
    evt = wx.CommandEvent(wx.EVT_LISTBOX.typeId, j.abas.GetId())
    evt.SetInt(i)
    j._ao_trocar_aba(evt)
    wx.MilliSleep(150)
print("abas construidas:", len(j._abas_feitas))
print("SMOKE OK")
j.Destroy()
app.Destroy()
