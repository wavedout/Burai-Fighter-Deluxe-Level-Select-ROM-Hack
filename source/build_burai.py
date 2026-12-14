#!/usr/bin/env python3
"""Build the Burai Fighter Deluxe menu patch for CRC32 3C86F5DB.

Assembly is emitted with a tiny label/fixup helper so the hack can be audited
and rebuilt without a particular assembler installation.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parent
if len(sys.argv) != 2:
    raise SystemExit("Usage: python3 source/build_burai.py /path/to/original.gb")
SOURCE = Path(sys.argv[1])
BUILD = ROOT.parent / "build"
BUILD.mkdir(exist_ok=True)
OUT = BUILD / "Burai Fighter Deluxe - Level Select v1.0.7.gb"
IPS = BUILD / "Burai Fighter Deluxe - Level Select.ips"
BPS = BUILD / "Burai Fighter Deluxe - Level Select.bps"


def bps_number(value: int) -> bytes:
    """Encode an unsigned integer using BPS's variable-length format."""
    encoded = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value == 0:
            encoded.append(byte | 0x80)
            return bytes(encoded)
        encoded.append(byte)
        value -= 1


def make_bps(source: bytes, target: bytes) -> bytes:
    """Create a compact BPS patch using SourceRead and TargetRead actions."""
    patch = bytearray(b"BPS1")
    patch.extend(bps_number(len(source)))
    patch.extend(bps_number(len(target)))
    patch.extend(bps_number(0))  # no metadata

    offset = 0
    while offset < len(target):
        equal = offset < len(source) and source[offset] == target[offset]
        start = offset
        while offset < len(target):
            matches = offset < len(source) and source[offset] == target[offset]
            if matches != equal:
                break
            offset += 1
        length = offset - start
        mode = 0 if equal else 1  # SourceRead or TargetRead
        patch.extend(bps_number(((length - 1) << 2) | mode))
        if mode == 1:
            patch.extend(target[start:offset])

    patch.extend(struct.pack("<I", zlib.crc32(source)))
    patch.extend(struct.pack("<I", zlib.crc32(target)))
    patch.extend(struct.pack("<I", zlib.crc32(patch)))
    return bytes(patch)

class Code:
    def __init__(self, base: int):
        self.base = base
        self.data = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str, str]] = []

    def here(self) -> int: return self.base + len(self.data)
    def label(self, name: str):
        assert name not in self.labels, name
        self.labels[name] = self.here()
    def b(self,*values: int): self.data.extend(values)
    def word(self,value: int): self.b(value&255,value>>8&255)
    def addr(self,op: int,value: int): self.b(op);self.word(value)
    def link(self,op: int,name: str,kind: str="word"):
        self.b(op)
        self.fixups.append((len(self.data),name,kind))
        self.b(0,0) if kind=="word" else self.b(0)
    def jp(self,name: str): self.link(0xC3,name)
    def call(self,name: str): self.link(0xCD,name)
    def jr(self,op: int,name: str): self.link(op,name,"rel")
    def text(self,s: str): self.data.extend(s.encode("ascii")+b"\0")
    def finish(self) -> bytes:
        for pos,name,kind in self.fixups:
            target=self.labels[name]
            if kind=="word": struct.pack_into("<H",self.data,pos,target)
            else:
                delta=target-(self.base+pos+1)
                if not -128<=delta<=127: raise ValueError(f"{name}: JR {delta} out of range")
                self.data[pos]=delta&255
        return bytes(self.data)

def ld_a(c: Code,value: int): c.b(0x3E,value)
def read(c: Code,addr: int): c.addr(0xFA,addr)
def write(c: Code,addr: int): c.addr(0xEA,addr)
def hl(c: Code,addr: int): c.addr(0x21,addr)
def de(c: Code,addr: int): c.addr(0x11,addr)
def call(c: Code,addr: int): c.addr(0xCD,addr)
def bit(c: Code,n: int): c.b(0xCB,0x47+n*8)
def draw(c: Code,s: str,dest: int):
    c.link(0x21,"text_"+s)
    de(c,dest)
    c.call("draw")

def build():
    raw=bytearray(SOURCE.read_bytes())
    assert len(raw)==65536 and zlib.crc32(raw)==0x3C86F5DB, "Wrong ROM revision"
    assert raw[0x147]==1 and raw[0x148]==1 and raw[0x149]==0
    rom=raw.copy()
    # Preserve the original VBlank handler byte-for-byte. Menu code runs DI
    # in bank 3; its fixed-bank wait enables IRQs only with bank 1 selected.
    # Preserve $0060 (joypad interrupt RETI) and use padding beside it.
    assert rom[0x51:0x58]==b"\0"*7
    assert rom[0x42:0x48]==bytes(6)
    assert rom[0x4B:0x50]==bytes(5)
    rom[0x51:0x57]=bytes.fromhex("3e 01 77 c3 bd 02")
    rom[0x42:0x46]=bytes.fromhex("ea 80 21 c9")
    rom[0x4B:0x4F]=bytes.fromhex("f3 c3 61 00")
    assert raw[0x61:0x70]==bytes(15)
    rom[0x61:0x70]=bytes.fromhex("3e 04 ea 80 21 cd c4 51 3e 01 ea 80 21 fb c9")
    assert rom[0x8d:0x90]==bytes.fromhex("cd a4 48")
    assert rom[0xa0:0xa3]==bytes.fromhex("cd 33 18")
    # Fixed-bank menu wait: IRQs run with bank 1 selected, then DI restores
    # bank 3 before returning to the menu. The separate bank-4 map reader
    # at 0061 is entered with DI through 004B and restores bank 1 before EI.
    # A bank-0 return trampoline and bank-3 entry, used only by Level Select.
    assert rom[0x08:0x10]==b"\0"*8
    assert rom[0xe8:0x100]==b"\0"*24
    rom[0x08:0x0e]=bytes.fromhex("3e 01 ea 80 21 e9")
    rom[0xe8:0xf7]=bytes.fromhex("3e 01 ea 80 21 fb cd 16 12 f3 3e 03 c3 42 00")
    rom[0xf7:0x100]=bytes.fromhex("f3 3e 03 ea 80 21 c3 f0 5d")
    # The title-return trampoline at 0051 restores bank 1 via HL=$2180.
    # Original NEW GAME reaches the original difficulty page and start path.
    # The fourth title item dispatches separately; its settings feed the
    # existing difficulty screen, whose confirmation optionally applies them.
    assert rom[0x37d:0x382]==bytes.fromhex("21 40 ff cb c6")
    rom[0x37d:0x382]=bytes.fromhex("cd 2c 75 00 00")
    assert rom[0x3f8:0x400]==bytes.fromhex("3e 9b cd 18 18 c3 4c 04")
    rom[0x3f8:0x400]=bytes.fromhex("c3 ac 71 00 00 00 00 00")
    for pos,old,new in ((0x374,0x54,0x4c),
                        (0x376,0x2e,0x1e), # title cursor x: center the block
                        (0x3b7,0x54,0x4c), # downward wrap reaches new NEW GAME row
                        (0x3c3,0x4c,0x44), # upward wrap: one row above NEW GAME
                        (0x422,0x03,0x04),(0x445,0x02,0x03),
                        (0x385,0xff,0x01)):
        assert rom[pos]==old;rom[pos]=new
    assert rom[0x4e3:0x4e6]==bytes.fromhex("c3 03 09")
    rom[0x4e3:0x4e6]=bytes.fromhex("c3 c9 73")
    assert rom[0x147b:0x1480]==bytes.fromhex("3e 1c cd 87 1c")
    rom[0x147b:0x1480]=bytes.fromhex("c3 a1 73 00 00")
    # The vanilla post-Ace route still preselects Ultimate. A Level Select
    # run preserves the player's selected difficulty when its fourth row draws.
    assert rom[0x522:0x527]==bytes.fromhex("3e 03 ea d8 c0")
    rom[0x522:0x527]=bytes.fromhex("cd d0 71 00 00")
    # Both the three-row and the Ultimate-enabled difficulty loops read
    # c0e4. Intercept their input read; for all non-B keys return the exact
    # original value. B returns to the screen this difficulty came from.
    for pos in (0x4B6,0x545):
        assert rom[pos:pos+3]==bytes.fromhex("fa e4 c0")
        rom[pos:pos+3]=bytes.fromhex("cd 30 72")
    # Shift the three menu lines up one row, add the fourth line, and leave
    # the logo and every footer tile at their original positions.
    t=Code(0x752C)
    hl(t,0xFF40);t.b(0xCB,0xBE) # LCD off
    hl(t,0x9A00);de(t,0x99DE);t.b(0x01,0x60,0x00)
    t.label("move");t.b(0x2A,0x12,0x13,0x0B,0x78,0xB1);t.jr(0x20,"move")
    hl(t,0x9A40);t.b(0x06,0x20,0xAF)
    t.label("erase");t.b(0x22,0x05);t.jr(0x20,"erase")
    hl(t,0x9A4A)
    for ch in "LEVEL SELECT":t.b(0x36,ord(ch)-32,0x23)
    hl(t,0xFF40);t.b(0xCB,0xFE,0xCB,0xC6,0xC9) # LCD on, original SET 0
    title=t.finish();print("title",len(title));assert len(title)<=112
    assert rom[0x752c:0x752c+112]==bytes(112)
    rom[0x752c:0x752c+len(title)]=title
    # In the password editor B normally erases the last character. If its
    # index is already zero, return to the title without changing passwords.
    p=Code(0x73A1)
    read(p,0xD105);p.b(0xB7);p.jr(0x28,"leave")
    ld_a(p,0x1C);call(p,0x1C87);p.addr(0xC3,0x1480)
    p.label("leave");p.b(0xAF);hl(p,0xC0D4)
    p.b(0x22,0x22,0x77) # clear d4, d5, d6 together
    p.addr(0xC3,0x02BD)
    password=p.finish();assert len(password)<=0x73B9-0x73A1
    assert rom[0x73A1:0x73A1+len(password)]==bytes(len(password))
    rom[0x73A1:0x73A1+len(password)]=password
    # The difficulty page reloads the title logo's $8800-$8fff graphic
    # tiles. Restore the logo from its original bank-2 source, while the LCD
    # is off, before handing control to the preserved settings tilemap.
    g=Code(0x757B)
    g.b(0xF3)
    g.label("wait");g.b(0xF0,0x44,0xFE,0x91);g.jr(0x38,"wait")
    hl(g,0xFF40);g.b(0xCB,0xBE)
    ld_a(g,2);hl(g,0x4800);de(g,0x8800);g.b(0x01,0x00,0x08)
    call(g,0x01B5);g.addr(0xC3,0x00F7)
    graphic=g.finish();assert len(graphic)<=0x759C-0x757B
    assert rom[0x757B:0x757B+len(graphic)]==bytes(len(graphic))
    rom[0x757B:0x757B+len(graphic)]=graphic

    d=Code(0x71AC)
    read(d,0xD103);d.b(0xFE,3);d.jr(0x20,"ordinary")
    ld_a(d,0x9B);call(d,0x1818)
    call(d,0x0FBF)
    d.addr(0xC3,0x00F7)
    d.label("ordinary");ld_a(d,0x9B);call(d,0x1818);d.addr(0xC3,0x044C)
    dispatch=d.finish();print("dispatch",len(dispatch));assert len(dispatch)<=95
    assert rom[0x71ac:0x71ac+95]==bytes(95)
    rom[0x71ac:0x71ac+len(dispatch)]=dispatch
    assert len(dispatch)<=0x71C6-0x71AC
    assert rom[0x71c6:0x71ca]==bytes(4)
    rom[0x71c6:0x71ca]=bytes.fromhex("fb c3 95 03") # EI after bank switch
    u=Code(0x71D0)
    read(u,0xD3F7);u.b(0x3D,0xC8)
    ld_a(u,3);write(u,0xC0D8);u.b(0xC9)
    unlock=u.finish();assert rom[0x71d0:0x71d0+len(unlock)]==bytes(len(unlock))
    rom[0x71d0:0x71d0+len(unlock)]=unlock
    # Dispatch from bank 1 through fixed-bank DI/bank-switch code. The
    # expanded inventory table lives in added bank 5, away from original data.
    w=Code(0x71DC);hl(w,0x4100);w.addr(0xC3,0x0B6C)
    equipment=w.finish();print("equipment",len(equipment));assert len(equipment)<=0x720B-0x71DC
    assert rom[0x71dc:0x71dc+len(equipment)]==bytes(len(equipment))
    rom[0x71dc:0x71dc+len(equipment)]=equipment
    # BCD99 is a legitimate finite reserve count (including HGDM). Infinite
    # behavior requires BOTH an active custom run and its Infinite setting.
    assert rom[0x0ab6:0x0ab9]==bytes.fromhex("fa c9 c0")
    rom[0x0ab6:0x0ab9]=bytes.fromhex("c3 17 72")
    death=Code(0x7217);hl(death,0x4200);death.addr(0xC3,0x0B6C)
    lost=death.finish();assert len(lost)<=0x724B-0x7217
    assert rom[0x7217:0x7217+len(lost)]==bytes(len(lost))
    rom[0x7217:0x7217+len(lost)]=lost
    difback=Code(0x7230)
    read(difback,0xC0E4);bit(difback,1);difback.b(0xC8) # RET Z
    difback.b(0xE1) # discard the CALL return address before either JP
    read(difback,0xD3F7);difback.b(0x3D)
    difback.addr(0xC2,0x02BD) # NEW GAME -> original title loader
    difback.addr(0xC3,0x757B) # LEVEL SELECT -> restore logo, then resume
    inp=difback.finish();assert len(inp)<=0x724B-0x7230
    assert rom[0x7230:0x7230+len(inp)]==bytes(len(inp))
    rom[0x7230:0x7230+len(inp)]=inp

    s=Code(0x73C9)
    read(s,0xD3F7);s.b(0x3D);s.jr(0x20,"vanilla")
    ld_a(s,2);write(s,0xD3F7)
    read(s,0xD3F8);write(s,0xC0D9)
    read(s,0xD3F0);write(s,0xC0D2)
    read(s,0xD3F1);s.b(0x5F,0x16,0)
    s.link(0x21,"life_table");s.b(0x19,0x7E);write(s,0xC0C9)
    read(s,0xD3F2);s.b(0xB7);s.jr(0x28,"configured_base")
    s.addr(0xC3,0x71DC) # equipment choices finish in a separate bank-1 stub
    # BASE also honors the chosen count; ordinary starts keep the stock path.
    s.label("configured_base");s.addr(0xC3,0x0920)
    s.label("vanilla");s.addr(0xC3,0x0903)
    # The fifth life choice must not extend this stub into the terrain
    # helper at $7401. Store the table in the already-protected death cave.
    s.labels["life_table"]=0x721D
    assert raw[0x721D:0x7222]==bytes(5)
    rom[0x721D:0x7222]=bytes((2,4,8,0x98,0x99))
    start=s.finish();print("start hook",len(start));assert len(start)<=0x7401-0x73C9
    assert rom[0x73c9:0x73c9+66]==bytes(66)
    rom[0x73c9:0x73c9+len(start)]=start
    # D3F7 is now a run-origin state: 0 ordinary, 1 pending, 2 Level Select.
    # Continue restores the selected allowance and non-Basic preset after
    # the stock gear reset. Ordinary starts/passwords retain stock behavior.
    # Use a previously empty added ROM bank; the fixed-bank trampoline keeps
    # interrupts disabled until bank 1 is restored before normal gameplay.
    assert raw[0x0B69:0x0B7A]==bytes.fromhex("fa d8 c0 21 9c 6c 5f 16 00 19 7e ea c9 c0 c3 20 09")
    # B69: Continue chooses 4000. B6C: DI, select bank 5, JP(HL).
    # B73: select bank 1, EI, JP(HL). No IRQ can run in bank 5.
    rom[0x0B69:0x0B7A]=bytes.fromhex("21 00 40 f3 3e 05 ea 80 21 e9 3e 01 ea 80 21 fb e9")
    continued=Code(0x4000)
    read(continued,0xD3F7);continued.b(0xFE,2);continued.jr(0x20,"stock")
    read(continued,0xD3F1);continued.b(0xFE,5);continued.jr(0x30,"stock")
    continued.link(0x21,"custom_lives");continued.jr(0x18,"lookup")
    continued.label("stock");read(continued,0xC0D8);continued.link(0x21,"stock_lives")
    continued.label("lookup");continued.b(0x5F,0x16,0,0x19,0x7E);write(continued,0xC0C9)
    continued.addr(0xC3,0x4300)
    continued.label("custom_lives");continued.b(2,4,8,0x98,0x99)
    continued.label("stock_lives");continued.data.extend(raw[0x6C9C:0x6CA0])
    continue_code=continued.finish()
    inventory=Code(0x4100)
    read(inventory,0xD3F2);inventory.b(0x87,0x87,0x5F,0x16,0)
    hl(inventory,0x4130);inventory.b(0x19)
    de(inventory,0xD1BD);inventory.b(0x06,4)
    inventory.label("copy");inventory.b(0x2A,0x12,0x13,0x05);inventory.jr(0x20,"copy")
    hl(inventory,0x0920);inventory.addr(0xC3,0x0B73)
    inventory_code=inventory.finish();assert len(inventory_code)<=0x30
    inventory_rows=[(0,0,0,0)]
    for weapon in range(3):
        for level in (1,5,10):
            row=[0,0,0,weapon+1];row[weapon]=level;inventory_rows.append(tuple(row))
    inventory_rows.extend((10,10,10,weapon) for weapon in (1,2,3))
    inventory_table=bytes(v for row in inventory_rows for v in row)
    loss=Code(0x4200)
    read(loss,0xD3F7);loss.b(0xFE,2);loss.jr(0x20,"finite")
    read(loss,0xD3F1);loss.b(0xFE,4);loss.jr(0x28,"restart")
    loss.label("finite");read(loss,0xC0C9);loss.b(0xD6,1,0x27,0xFE,0x99)
    loss.jr(0x28,"over");write(loss,0xC0C9)
    loss.label("restart");loss.addr(0xC3,0x4300)
    loss.label("over");hl(loss,0x0AC6);loss.addr(0xC3,0x0B73)
    loss_code=loss.finish()
    # Called only after the original death/Continue equipment-loss logic.
    # A single-weapon preset restores its selected counter and active weapon;
    # other counters keep the original game's retention/loss rules. ALL MAX
    # uses the initial inventory copier to replenish all three counters.
    # BASE and ordinary/password runs make no equipment writes here.
    restore=Code(0x4300)
    read(restore,0xD3F7);restore.b(0xFE,2);restore.jr(0x20,"done")
    read(restore,0xD3F2);restore.b(0xFE,1);restore.jr(0x38,"done")
    restore.b(0xFE,13);restore.jr(0x30,"done")
    restore.b(0xFE,10);restore.addr(0xD2,0x4100) # JP NC, inventory
    restore.b(0x87,0x87,0x5F,0x16,0)
    hl(restore,0x4130);restore.b(0x19,0xE5,0x23,0x23,0x23,0x7E)
    write(restore,0xD1C0)
    restore.b(0x3D,0x5F,0xE1,0x19,0x7E) # row[selected weapon - 1]
    hl(restore,0xD1BD);restore.b(0x19,0x77)
    restore.label("done");hl(restore,0x0920);restore.addr(0xC3,0x0B73)
    restore_code=restore.finish();assert len(restore_code)<=0x100
    assert len(continue_code)<=0x100 and len(loss_code)<=0x100
    # Original HUD font loading and number formatting are left untouched.
    # These bank-1 bytes are map-block data, protected by the pristine bank-4
    # copy and decoder redirection below, just like the existing start stubs.
    title_clear=Code(0x7421);title_clear.b(0xF3,0xAF);write(title_clear,0xD3F7)
    hl(title_clear,0xFF40);title_clear.addr(0xC3,0x02C1)
    title_clear_code=title_clear.finish();assert len(title_clear_code)==11
    assert raw[0x7421:0x742C]==bytes(11)
    rom[0x7421:0x742C]=title_clear_code
    # All full title loads clear the origin marker. RST08 guarantees bank 1
    # before the cleanup, even for a title return from another ROM bank.
    assert raw[0x02BD:0x02C1]==bytes.fromhex("f3 21 40 ff")
    rom[0x02BD:0x02C1]=bytes.fromhex("21 21 74 cf")

    c=Code(0x5DF0)
    # Reserve D3F0-D3F8 outside the original D1C8-D247 object pool.
    # Dedicated config state: stage, lives choice (3/5/9/99/infinite), weapon,
    # cursor, previous/new joypad, menu bank flag, run origin, old unlock.
    c.b(0xAF)
    for addr in (0xD3F0,0xD3F2,0xD3F3,0xD3F4,0xD3F5,0xD3F7):write(c,addr)
    ld_a(c,1);write(c,0xD3F1)
    ld_a(c,3);write(c,0xD3F6)
    # Preserve the title logo in rows 8-13. Snapshot rows 14-25 and put
    # the original TAXAN logo and copyright lines back into rows 20-24.
    c.label("wait_lcd");c.b(0xF0,0x44,0xFE,0x91);c.jr(0x38,"wait_lcd")
    hl(c,0xFF40);c.b(0xCB,0xBE) # RES 7,[HL]
    hl(c,0x99C0);de(c,0x9C00);c.b(0x01,0x80,0x01)
    c.label("backup");c.b(0x2A,0x12,0x13,0x0B,0x78,0xB1);c.jr(0x20,"backup")
    hl(c,0x99C0);c.b(0x01,0x80,0x01) # BC = 12 * 32
    c.label("clear");c.b(0x36,0,0x23,0x0B,0x78,0xB1);c.jr(0x20,"clear")
    hl(c,0x9CC0);de(c,0x9A80);c.b(0x01,0xA0,0x00)
    c.label("footer");c.b(0x2A,0x12,0x13,0x0B,0x78,0xB1);c.jr(0x20,"footer")
    # Hide the old difficulty cursor sprite. VBlank DMA copies this shadow OAM.
    hl(c,0xC000);c.b(0x06,0xA0,0xAF)
    c.label("clear_oam");c.b(0x22,0x05);c.jr(0x20,"clear_oam")
    for s,at in (("LEVEL SELECT",0x99E9),
                 ("STAGE",0x9A09),("LIVES",0x9A29),
                 ("WEAPONS",0x9A49)):
        draw(c,s,at)
    c.call("update")
    hl(c,0xFF40);c.b(0xCB,0xFE,0x00) # SET 7,[HL], keep interrupts disabled in bank 3
    # The key that selected a difficulty may still be held. Take one sample
    # before accepting new button edges in this screen.
    c.call("poll")

    c.label("loop")
    call(c,0x00E8) # Wait in fixed bank with bank 1 selected; return to bank 3 with DI.
    c.call("poll")
    read(c,0xD3F5)
    bit(c,3);c.jr(0x28,"not_start");c.jp("start")
    c.label("not_start")
    bit(c,1);c.jr(0x28,"not_back");c.jp("back")
    c.label("not_back")
    bit(c,6);c.jr(0x20,"up")
    bit(c,7);c.jr(0x20,"down")
    bit(c,4);c.jr(0x20,"plus")
    bit(c,0);c.jr(0x20,"plus")
    bit(c,5);c.jr(0x20,"minus")
    c.jp("loop")

    c.label("up")
    read(c,0xD3F3);c.b(0x3D,0xFE,0xFF);c.jr(0x20,"sel_store")
    ld_a(c,2)
    c.label("sel_store");write(c,0xD3F3);c.jp("refresh")
    c.label("down")
    read(c,0xD3F3);c.b(0x3C,0xFE,0x03);c.jr(0x20,"sel_store")
    c.b(0xAF);c.jr(0x18,"sel_store")
    c.label("plus")
    read(c,0xD3F3);c.b(0xB7);c.jr(0x20,"toggle")
    read(c,0xD3F0);c.b(0x3C,0xFE,0x05);c.jr(0x20,"stage_store")
    c.b(0xAF);c.jr(0x18,"stage_store")
    c.label("minus")
    read(c,0xD3F3);c.b(0xB7);c.jr(0x20,"toggle_minus")
    read(c,0xD3F0);c.b(0x3D,0xFE,0xFF);c.jr(0x20,"stage_store")
    ld_a(c,4)
    c.label("stage_store");write(c,0xD3F0);c.jp("refresh")
    c.label("toggle")
    read(c,0xD3F3);c.b(0xFE,1);c.jr(0x20,"gear_toggle")
    read(c,0xD3F1);c.b(0x3C,0xFE,5);c.jr(0x20,"life_store")
    c.b(0xAF)
    c.label("life_store");write(c,0xD3F1);c.jr(0x18,"refresh")
    c.label("gear_toggle")
    read(c,0xD3F2);c.b(0x3C,0xFE,13);c.jr(0x20,"gear_store")
    c.b(0xAF)
    c.label("gear_store");write(c,0xD3F2)
    c.label("refresh");c.call("safe_update");c.jp("loop")
    c.label("toggle_minus")
    read(c,0xD3F3);c.b(0xFE,1);c.jr(0x20,"gear_minus")
    read(c,0xD3F1);c.b(0x3D,0xFE,0xFF);c.jr(0x20,"life_store")
    ld_a(c,4);c.jr(0x18,"life_store")
    c.label("gear_minus")
    read(c,0xD3F2);c.b(0x3D,0xFE,0xFF);c.jr(0x20,"gear_store")
    ld_a(c,12);c.jr(0x18,"gear_store")

    c.label("back")
    c.addr(0xC3,0x7E80)
    c.label("start")
    read(c,0xC0D9);write(c,0xD3F8)
    ld_a(c,1);write(c,0xC0D9);write(c,0xD3F7)
    c.b(0xAF);write(c,0xC0D8)
    c.b(0xF3,0xAF);write(c,0xD3F6);hl(c,0x0463);c.addr(0xC3,0x0008)

    # Newly pressed button edges. Layout matches the game's input bits:
    # A/B/Select/Start = bits 0..3; Right/Left/Up/Down = bits 4..7.
    c.label("poll")
    ld_a(c,0x20);c.b(0xE0,0,0xF0,0,0xF0,0,0x2F,0xCB,0x37,0xE6,0xF0,0x47)
    ld_a(c,0x10);c.b(0xE0,0,0xF0,0,0xF0,0,0x2F,0xE6,0x0F,0xB0,0x47)
    ld_a(c,0x30);c.b(0xE0,0)
    read(c,0xD3F4);c.b(0x2F,0xA0);write(c,0xD3F5)
    c.b(0x78);write(c,0xD3F4);c.b(0xC9)

    c.label("update")
    read(c,0xD3F0);c.b(0xC6,0x65);write(c,0x9A12)
    # The field text is always rewritten from its beginning and padded with
    # spaces so toggling a short value never leaves stray characters.
    read(c,0xD3F1);c.b(0x87,0x5F,0x16,0)
    c.link(0x21,"lives_table");c.b(0x19,0x2A,0x66,0x6F)
    de(c,0x9A32);c.call("draw")
    read(c,0xD3F2);c.b(0x87,0x5F,0x16,0)
    c.link(0x21,"weapon_table");c.b(0x19,0x2A,0x66,0x6F)
    de(c,0x9A52);c.call("draw")
    c.call("equipped_label")
    read(c,0xD3F2);c.b(0x87,0x5F,0x16,0)
    c.link(0x21,"weapon_subtable");c.b(0x19,0x2A,0x66,0x6F)
    de(c,0x9A72);c.call("draw")
    c.b(0xAF)
    for addr in (0x9A07,0x9A27,0x9A47):write(c,addr)
    read(c,0xD3F3);c.b(0xB7);c.jr(0x28,"mark_stage")
    c.b(0x3D);c.jr(0x28,"mark_lives")
    ld_a(c,0x1D);write(c,0x9A47);c.b(0xC9)
    c.label("mark_stage");ld_a(c,0x1D);write(c,0x9A07);c.b(0xC9)
    c.label("mark_lives");ld_a(c,0x1D);write(c,0x9A27);c.b(0xC9)

    # Update in VBlank without switching the LCD off (which flashed white).
    c.label("safe_update")
    c.b(0xF3)
    c.label("safe_ready");c.b(0xF0,0x44,0xFE,0x90);c.jr(0x30,"safe_ready")
    c.label("safe_wait");c.b(0xF0,0x44,0xFE,0x90);c.jr(0x38,"safe_wait")
    c.call("update")
    c.b(0xC9)

    # Keep the small drawing helper and three pointer tables in the unused
    # bank-3 tail to leave room for directional controls in the menu body.
    x=Code(0x7F10)
    x.label("draw")
    x.b(0x2A,0xB7,0xC8) # [HL++], terminator, RET if zero
    # The font's number tiles live at $64+digit, while uppercase letters
    # follow ASCII minus $20. Handle both in one field renderer.
    x.b(0xFE,0x30);x.jr(0x38,"letter")
    x.b(0xFE,0x3A);x.jr(0x30,"letter")
    x.b(0xC6,0x34);x.jr(0x18,"store")
    x.label("letter");x.b(0xD6,0x20)
    x.label("store");x.b(0x12,0x13)
    x.jr(0x18,"draw")
    x.label("weapon_table")
    for s in ("BASE   ",)+("LASER  ",)*3+("RING   ",)*3+("MISSILE",)*3+("ALL MAX",)*3:
        x.fixups.append((len(x.data),"text_"+s,"word"));x.b(0,0)
    x.label("weapon_subtable")
    for s in ("       ",)+("LEVEL 1","LEVEL 2","LEVEL 3")*3+("LASER  ","RING   ","MISSILE"):
        x.fixups.append((len(x.data),"text_"+s,"word"));x.b(0,0)
    x.label("lives_table")
    for s in ("3       ","5       ","9       ","99      ","INFINITE"):
        x.fixups.append((len(x.data),"text_"+s,"word"));x.b(0,0)
    # Eight-character label shares the WEAPONS left edge. Move all values
    # one column right to retain a space after EQUIPPED. Clear the full label
    # when leaving ALL MAX, so ordinary level choices retain their layout.
    x.label("equipped_label")
    read(x,0xD3F2);x.b(0xFE,10)
    x.link(0x21,"text_        ");x.jr(0x38,"equipped_draw")
    x.link(0x21,"text_EQUIPPED")
    x.label("equipped_draw");de(x,0x9A69);x.call("draw");x.b(0xC9)
    # $00F7 enters here on either the first Level Select visit or when B is
    # pressed on its difficulty page. On return, the BG at $9800 still holds
    # the settings screen; only the difficulty window covers it. Preserve all
    # selected values, hide that window/cursor, and consume the held B press.
    x.label("entry")
    read(x,0xD3F7);x.b(0xB7);x.addr(0xCA,0x5DF0)
    x.label("resume")
    ld_a(x,0x90);x.b(0xE0,0x4A) # WY=$90 hides the difficulty window
    ld_a(x,3);write(x,0xD3F6)
    hl(x,0xC000);x.b(0x06,0xA0,0xAF)
    x.label("clear_cursor");x.b(0x22,0x05);x.jr(0x20,"clear_cursor")
    hl(x,0xFF40);x.b(0xCB,0xFE) # turn LCD back on after restoring logo
    x.call("safe_update")
    x.call("poll")
    x.b(0x00);x.jp("loop")
    strings=bytearray()
    for s in ("LEVEL SELECT","STAGE","LIVES","WEAPONS",
              "BASE   ","LASER  ","RING   ","MISSILE",
              "ALL MAX","LEVEL 1","LEVEL 2","LEVEL 3","EQUIPPED","        ",
              "       ","3       ","5       ","9       ","99      ","INFINITE"):
        c.labels["text_"+s]=x.labels["text_"+s]=0x7DD6+len(strings)
        strings.extend(s.encode("ascii")+b"\0")
    c.labels.update(x.labels)
    x.labels.update(c.labels)
    body=c.finish()
    extra=x.finish()
    assert rom[0xfd:0x100]==bytes.fromhex("c3 f0 5d")
    rom[0xfe:0x100]=struct.pack("<H",x.labels["entry"])
    print(f"bank 3 menu: {len(body)} bytes of 529 free, strings: {len(strings)} of 170")
    if len(body)>529:raise ValueError("menu overflows bank 3 free area")
    if len(strings)>170:raise ValueError("strings overlap the bank-3 return routine")
    start=0xDDF0
    assert rom[start:start+529]==b"\0"*529
    rom[start:start+len(body)]=body
    assert rom[0xFDD6:0xFDD6+299]==b"\0"*299
    rom[0xFDD6:0xFDD6+len(strings)]=strings
    assert rom[0xFF10:0xFF10+len(extra)]==bytes(len(extra))
    rom[0xFF10:0xFF10+len(extra)]=extra
    # Restore the original title tilemap snapshot and cursor on B. The
    # settings page inherited its logo, so no slow title reload is needed.
    b=Code(0x7E80)
    read(b,0xD3F7);b.b(0xB7);b.jr(0x28,"quick")
    # Difficulty overwrites our backup tilemap at $9C00. Reload the title,
    # restoring its original Ultimate availability and clearing the origin.
    b.b(0xF3,0xAF);write(b,0xD3F7);write(b,0xD3F6)
    read(b,0xD3F8);write(b,0xC0D9)
    hl(b,0x2180);b.addr(0xC3,0x0051)
    b.label("quick")
    b.b(0xF3)
    b.label("wait");b.b(0xF0,0x44,0xFE,0x91);b.jr(0x38,"wait")
    hl(b,0xFF40);b.b(0xCB,0xBE)
    hl(b,0x9C00);de(b,0x99C0);b.b(0x01,0x80,0x01)
    b.label("restore");b.b(0x2A,0x12,0x13,0x0B,0x78,0xB1);b.jr(0x20,"restore")
    for addr,value in ((0xC000,0x4C),(0xC001,0x1E),(0xC002,0x1D),
                       (0xC003,0),(0xD103,0),(0xD3F6,0)):
        ld_a(b,value);write(b,addr)
    hl(b,0xFF40);b.b(0xCB,0xC6,0xCB,0xCE,0xCB,0xFE)
    call(b,0xFF80) # copy the restored cursor sprite to hardware OAM
    hl(b,0x71C6);b.addr(0xC3,0x0008)
    back=b.finish();assert len(back)<0x80
    assert rom[0xFE80:0xFE80+len(back)]==bytes(len(back))
    rom[0xFE80:0xFE80+len(back)]=back

    # GBC VRAM boundary reads may return non-FF bus data. Do not infer
    # accessibility from FF; read only inside a stable HBlank/VBlank window.
    # All four callers are main-loop collision queries with interrupts enabled.
    assert rom[0x7401:0x740B] == bytes(10)
    rom[0x7401:0x740B] = bytes.fromhex("f3 f0 41 e6 02 20 fa 7e fb c9")
    assert rom[0x46CB:0x46D0] == bytes.fromhex("7e fe ff 28 fb")
    rom[0x46CB:0x46D0] = bytes.fromhex("cd 01 74 00 00")

    # The apparent zero-filled caves in bank 1 are live scrolling-map data.
    # Read map blocks from a pristine copy of the original bank instead.
    assert rom[0x51A8:0x51AB] == bytes.fromhex("cd c4 51")
    rom[0x51A8:0x51AB] = bytes.fromhex("cd 4b 00")
    # All metatile definitions remain identical; only block-map reads need
    # the pristine bank. No original table content is inferred unused.
    assert rom[0x75C9:0x8000] == raw[0x75C9:0x8000]
    assert rom[0x70:0xB2] == raw[0x70:0xB2]
    assert rom[0xB2:0xE8] == raw[0xB2:0xE8] # original serial IRQ
    assert rom[0x1A7:0x1B5] == raw[0x1A7:0x1B5] # original STAT IRQ
    rom.extend(bytes(65536))
    rom[0x10000:0x14000] = raw[0x4000:0x8000]
    assert rom[0x14000:0x14000+len(continue_code)]==bytes(len(continue_code))
    for address,code in ((0x14000,continue_code),(0x14100,inventory_code),
                         (0x14130,inventory_table),(0x14200,loss_code),
                         (0x14300,restore_code)):
        assert rom[address:address+len(code)]==bytes(len(code))
        rom[address:address+len(code)]=code
    for a,b in ((0x095D,0x096B),(0x4809,0x481D),(0x4AB3,0x4ABE),(0x8000,0x8170)):
        assert rom[a:b]==raw[a:b], "Original HUD/font code or glyphs changed"
    rom[0x148] = 2 # 128 KiB, MBC1 with no RAM

    # Nintendo cartridge checksums. The image is 128 KiB MBC1/no RAM.
    rom[0x14d]=(-sum(rom[0x134:0x14d])-25)&255
    total=(sum(rom[:0x14e])+sum(rom[0x150:]))&65535
    rom[0x14e:0x150]=struct.pack(">H",total)
    OUT.write_bytes(rom)
    # IPS hunks, contiguous diff runs, capped at 65535 bytes each.
    ips=bytearray(b"PATCH")
    changed=[i for i,b in enumerate(rom) if i>=len(raw) or raw[i]!=b]
    runs=[]
    for p in changed:
        if runs and p==runs[-1][-1]+1 and len(runs[-1])<65535:runs[-1].append(p)
        else:runs.append([p])
    for run in runs:
        pos=run[0];data=rom[pos:run[-1]+1]
        ips.extend(pos.to_bytes(3,"big")+len(data).to_bytes(2,"big")+data)
    ips.extend(b"EOF")
    IPS.write_bytes(ips)
    bps = make_bps(bytes(raw), bytes(rom))
    BPS.write_bytes(bps)
    print("ROM",OUT,"SHA256",hashlib.sha256(rom).hexdigest(),
          "IPS",len(ips),"bytes","BPS",len(bps),"bytes")

if __name__=="__main__":build()
