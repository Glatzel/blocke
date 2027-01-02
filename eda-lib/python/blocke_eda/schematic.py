"""KiCad 10 schematic builder with exact KiCad label orientations and collision checking."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from .parts import LIB_NAME, PartSpec
from .symbols import SYM_BOXES, SYM_PINS, build_symbol_entries

NAMESPACE = uuid.UUID("7f31b2c4-5d0a-4a8e-9b1c-0e2f4a6b8c9d")


def stable_uid(seed: str) -> str:
    return str(uuid.uuid5(NAMESPACE, seed))


def snap(val: float) -> float:
    return round(round(val / 2.54) * 2.54, 2)


def sch_pin(dx: float, dy: float, sx: float, sy: float) -> tuple[float, float]:
    return (round(sx + dx, 2), round(sy - dy, 2))


@dataclass(frozen=True)
class PortDef:
    name: str
    shape: str = "bidirectional"  # input, output, bidirectional, passive
    side: str = "L"  # "L" or "R"


@dataclass(frozen=True)
class PlacedBox:
    kind: str  # "text", "sym_body", "sheet_body"
    label: str
    x0: float
    y0: float
    x1: float
    y1: float


def _text_width(text: str, font_size: float) -> float:
    lines = text.split("\n")
    max_len = max((len(ln) for ln in lines), default=1)
    return max_len * font_size * 0.90 + 0.8


def _text_height(text: str, font_size: float) -> float:
    n_lines = max(1, len(text.split("\n")))
    return n_lines * font_size * 1.45


class SchematicBuilder:
    """Build KiCad 10 `.kicad_sch` files with deterministic UUIDs and collision checks.

    Parameters
    ----------
    project_name : str
        KiCad project name used for sheet instances.
    sheet_id : str
        Stable identifier for this schematic sheet.
    title : str
        Title block heading.
    comment : str
        Title block comment line.
    rev : str, optional
        Schematic revision string.
    paper : str, optional
        Paper size name (e.g., ``"A3"``).
    label_mode : str, optional
        Label style: ``"local"`` or ``"global"``.
    instance_path : str or None, optional
        Explicit hierarchical instance path override.
    """

    def __init__(
        self,
        project_name: str,
        sheet_id: str,
        title: str,
        comment: str,
        rev: str = "v1.1",
        paper: str = "A3",
        label_mode: str = "local",
        instance_path: str | None = None,
    ) -> None:
        self.project_name = project_name
        self.sheet_id = sheet_id
        self.root_uuid = stable_uid(f"sch_{project_name}_{sheet_id}")
        self.instance_path = instance_path or f"/{self.root_uuid}"
        self.title = title
        self.comment = comment
        self.rev = rev
        self.paper = paper
        self.label_mode = label_mode
        self.items: list[str] = []
        self.ports: list[PortDef] = []
        self.boxes: list[PlacedBox] = []
        self.seq = 0
        self.refs_used: set[str] = set()

    def _u(self, tag: str) -> str:
        self.seq += 1
        return stable_uid(f"{self.project_name}_{self.sheet_id}_{tag}_{self.seq}")

    def _record_text(
        self,
        label: str,
        text: str,
        x: float,
        y: float,
        font_size: float,
        just_h: str = "center",
        just_v: str = "center",
        rot: int = 0,
    ) -> None:
        w = _text_width(text, font_size)
        h = _text_height(text, font_size)
        if rot in (90, 270):
            w, h = h, w
        if just_h == "left":
            x0, x1 = x, x + w
        elif just_h == "right":
            x0, x1 = x - w, x
        else:
            x0, x1 = x - w / 2.0, x + w / 2.0

        if just_v == "top":
            y0, y1 = y, y + h
        elif just_v == "bottom":
            y0, y1 = y - h, y
        else:
            y0, y1 = y - h / 2.0, y + h / 2.0

        self.boxes.append(PlacedBox("text", f"{label}='{text}'", x0, y0, x1, y1))

    def add_note(
        self, x: float, y: float, text: str, size: float = 1.27, bold: bool = False
    ) -> None:
        x, y = snap(x), snap(y)
        esc = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        bold_str = " (bold yes)" if bold else ""
        self.items.append(
            f'\t(text "{esc}" (exclude_from_sim no) (at {x} {y} 0) '
            f'(effects (font (size {size} {size}){bold_str}) (justify left top)) (uuid "{self._u("txt")}"))'
        )
        self._record_text("note", text, x, y, size, just_h="left", just_v="top")

    def add_box(self, x0: float, y0: float, x1: float, y1: float, title: str) -> None:
        x0, y0, x1, y1 = snap(x0), snap(y0), snap(x1), snap(y1)
        self.items.append(
            f"\t(rectangle (start {x0} {y0}) (end {x1} {y1}) "
            f'(stroke (width 0.25) (type dash)) (fill (type none)) (uuid "{self._u("rect")}"))'
        )
        self.add_note(x0 + 2.54, y0 + 2.54, title, size=1.6, bold=True)

    def _emit_label(self, net: str, x: float, y: float, side: str) -> None:
        """Emit a local or global label extending away from a wire endpoint.

        Parameters
        ----------
        net : str
            Net name to attach to the label.
        x : float
            Wire endpoint X coordinate in millimeters.
        y : float
            Wire endpoint Y coordinate in millimeters.
        side : str
            Direction to extend the label: ``"L"``, ``"R"``, ``"U"``, or ``"D"``.
        """
        if self.label_mode == "global":
            rot, just = {
                "L": (180, "right"),
                "R": (0, "left"),
                "U": (90, "left"),
                "D": (270, "right"),
            }[side]
            self.items.append(
                f'\t(global_label "{net}" (shape bidirectional) (at {x} {y} {rot})\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify {just})) (uuid "{self._u("gl")}")\n'
                f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
                f"\t)"
            )
            flag_h = "right" if side == "L" else ("left" if side == "R" else "center")
            self._record_text(
                "glabel", net, x, y, 1.016, just_h=flag_h, just_v="center", rot=rot
            )
            return

        # KiCad 10 local labels: NEVER use rot=180 on horizontal labels (rot=180 flips text back
        # across the wire!). Always use rot=0 with `justify right bottom` (extending left) or
        # `justify left bottom` (extending right).
        if side == "L":
            self.items.append(
                f'\t(label "{net}" (at {x} {y} 0)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify right bottom)) (uuid "{self._u("lbl")}")\n'
                f"\t)"
            )
            self._record_text(
                "label", net, x, y - 0.15, 1.016, just_h="right", just_v="bottom"
            )
        elif side == "R":
            self.items.append(
                f'\t(label "{net}" (at {x} {y} 0)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify left bottom)) (uuid "{self._u("lbl")}")\n'
                f"\t)"
            )
            self._record_text(
                "label", net, x, y - 0.15, 1.016, just_h="left", just_v="bottom"
            )
        elif side == "U":
            self.items.append(
                f'\t(label "{net}" (at {x} {y} 90)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify left bottom)) (uuid "{self._u("lbl")}")\n'
                f"\t)"
            )
            self._record_text(
                "label", net, x, y, 1.016, just_h="center", just_v="bottom", rot=90
            )
        else:
            self.items.append(
                f'\t(label "{net}" (at {x} {y} 0)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify left top)) (uuid "{self._u("lbl")}")\n'
                f"\t)"
            )
            self._record_text(
                "label", net, x, y + 0.15, 1.016, just_h="left", just_v="top"
            )

    def add_port(
        self, port: PortDef, x: float, y: float, net: str | None = None
    ) -> None:
        """Expose a sheet port via hierarchical label and matching local label.

        Parameters
        ----------
        port : PortDef
            Port definition describing name, shape, and side.
        x : float
            Port anchor X coordinate in millimeters.
        y : float
            Port anchor Y coordinate in millimeters.
        net : str or None, optional
            Local net name override; defaults to ``port.name``.
        """
        self.ports.append(port)
        if self.label_mode != "local":
            return
        x, y = snap(x), snap(y)
        wire_net = net or port.name
        if port.side == "L":
            # hierarchical_label extends LEFT from x; wire goes RIGHT to wx; local label extends RIGHT from wx
            wx = round(x + 2.54, 2)
            self.items.append(
                f'\t(wire (pts (xy {x} {y}) (xy {wx} {y})) (stroke (width 0) (type default)) (uuid "{self._u("pw")}"))'
            )
            self.items.append(
                f'\t(hierarchical_label "{port.name}" (shape {port.shape}) (at {x} {y} 180)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify right)) (uuid "{self._u("hl")}")\n'
                f"\t)"
            )
            self._record_text(
                "hlabel", port.name, x, y, 1.016, just_h="right", just_v="center"
            )
            self._emit_label(wire_net, wx, y, "R")
        else:
            # hierarchical_label extends RIGHT from x; wire goes LEFT to wx; local label extends LEFT from wx
            wx = round(x - 2.54, 2)
            self.items.append(
                f'\t(wire (pts (xy {x} {y}) (xy {wx} {y})) (stroke (width 0) (type default)) (uuid "{self._u("pw")}"))'
            )
            self.items.append(
                f'\t(hierarchical_label "{port.name}" (shape {port.shape}) (at {x} {y} 0)\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify left)) (uuid "{self._u("hl")}")\n'
                f"\t)"
            )
            self._record_text(
                "hlabel", port.name, x, y, 1.016, just_h="left", just_v="center"
            )
            self._emit_label(wire_net, wx, y, "L")

    def add_part(
        self,
        part: PartSpec,
        ref: str,
        x: float,
        y: float,
        nets: dict[str, str],
        value_override: str | None = None,
        dnp: bool = False,
        in_bom: bool = True,
    ) -> None:
        self.add_sym(
            sym=part.symbol,
            ref=ref,
            val=value_override or part.value,
            fp=part.footprint,
            x=x,
            y=y,
            nets=nets,
            lcsc=part.lcsc,
            desc=part.description,
            dnp=dnp,
            in_bom=in_bom,
        )

    def add_sym(
        self,
        sym: str,
        ref: str,
        val: str,
        fp: str,
        x: float,
        y: float,
        nets: dict[str, str],
        lcsc: str = "",
        desc: str = "",
        dnp: bool = False,
        in_bom: bool = True,
    ) -> None:
        if ref in self.refs_used:
            raise ValueError(
                f"Duplicate reference designator '{ref}' in sheet '{self.sheet_id}'"
            )
        self.refs_used.add(ref)

        x, y = snap(x), snap(y)
        hw, hh = SYM_BOXES[sym]
        su = self._u(f"sym_{ref}")
        pins_xml = "\n".join(
            f'\t\t(pin "{p}" (uuid "{self._u(f"p_{ref}_{p}")}"))' for p in SYM_PINS[sym]
        )
        dnp_str = "yes" if dnp else "no"
        bom_str = "yes" if in_bom else "no"
        lcsc_prop = (
            f'\n\t\t(property "LCSC" "{lcsc}" (at {x} {y} 0) (hide yes) (effects (font (size 1.0 1.0))))'
            if lcsc
            else ""
        )
        fp_field = f"{LIB_NAME}:{fp}" if fp else ""

        if sym == "PWR_FLAG":
            ref_y = round(y - 2.0, 2)
            val_y = round(y - 4.0, 2)
            ref_hide = " (hide yes)"
        else:
            ref_y = round(y - hh - 1.9, 2)
            val_y = round(y + hh + 1.9, 2)
            ref_hide = ""

        self.items.append(
            f'\t(symbol (lib_id "{LIB_NAME}:{sym}") (at {x} {y} 0) (unit 1)\n'
            f"\t\t(exclude_from_sim no) (in_bom {bom_str}) (on_board {bom_str}) (dnp {dnp_str})\n"
            f'\t\t(uuid "{su}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x} {ref_y} 0){ref_hide} (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Value" "{val}" (at {x} {val_y} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "{fp_field}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Datasheet" "" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Description" "{desc}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_prop}\n'
            f"{pins_xml}\n"
            f'\t\t(instances (project "{self.project_name}" (path "{self.instance_path}" (reference "{ref}") (unit 1))))\n'
            f"\t)"
        )
        self.boxes.append(PlacedBox("sym_body", ref, x - hw, y - hh, x + hw, y + hh))
        if sym != "PWR_FLAG":
            self._record_text(
                f"ref({ref})", ref, x, ref_y, 1.016, just_h="center", just_v="center"
            )
        self._record_text(
            f"val({ref})", val, x, val_y, 1.016, just_h="center", just_v="center"
        )

        for pnum, (dx, dy, side) in SYM_PINS[sym].items():
            px, py = sch_pin(dx, dy, x, y)
            net = nets.get(pnum, "NC")
            if net == "NC":
                self.items.append(
                    f'\t(no_connect (at {px} {py}) (uuid "{self._u("nc")}"))'
                )
            else:
                if side == "L":
                    wx, wy = round(px - 2.54, 2), py
                elif side == "R":
                    wx, wy = round(px + 2.54, 2), py
                elif side == "U":
                    wx, wy = px, round(py - 2.54, 2)
                else:
                    wx, wy = px, round(py + 2.54, 2)
                self.items.append(
                    f'\t(wire (pts (xy {px} {py}) (xy {wx} {wy})) (stroke (width 0) (type default)) (uuid "{self._u("w")}"))'
                )
                self._emit_label(net, wx, wy, side)

    def add_sheet(
        self,
        sheet_name: str,
        sheet_file: str,
        sheet_uuid: str,
        x: float,
        y: float,
        w: float,
        ports: list[PortDef],
        port_nets: dict[str, str],
        page_num: str,
    ) -> None:
        """Instantiate a reusable hierarchical sub-sheet inside a parent schematic.

        Parameters
        ----------
        sheet_name : str
            Display name of the sheet instance.
        sheet_file : str
            Relative path to the child ``.kicad_sch`` file.
        sheet_uuid : str
            Deterministic UUID of the sheet instance.
        x : float
            Top-left X coordinate in millimeters.
        y : float
            Top-left Y coordinate in millimeters.
        w : float
            Sheet rectangle width in millimeters.
        ports : list of PortDef
            Port definitions exposed on the sheet boundary.
        port_nets : dict of str to str
            Mapping from port name to parent net name (or ``"NC"``).
        page_num : str
            Page number string recorded in sheet instances.
        """
        x, y, w = snap(x), snap(y), snap(w)
        left_ports = [p for p in ports if p.side == "L"]
        right_ports = [p for p in ports if p.side == "R"]
        rows = max(len(left_ports), len(right_ports), 1)
        pin_pitch = 3.81
        h = snap(max(15.24, 7.62 + rows * pin_pitch))

        pin_blocks: list[str] = []
        wire_blocks: list[str] = []

        for idx, p in enumerate(left_ports):
            py = snap(y + 5.08 + idx * pin_pitch)
            pin_blocks.append(
                f'\t\t(pin "{p.name}" {p.shape} (at {x} {py} 180)\n'
                f'\t\t\t(effects (font (size 1.016 1.016)) (justify left)) (uuid "{self._u("sp")}")\n'
                f"\t\t)"
            )
            net = port_nets.get(p.name, "NC")
            if net == "NC":
                wire_blocks.append(
                    f'\t(no_connect (at {x} {py}) (uuid "{self._u("snc")}"))'
                )
            else:
                wx = round(x - 5.08, 2)
                wire_blocks.append(
                    f'\t(wire (pts (xy {x} {py}) (xy {wx} {py})) (stroke (width 0) (type default)) (uuid "{self._u("sw")}"))'
                )
                self._emit_label(net, wx, py, "L")

        for idx, p in enumerate(right_ports):
            py = snap(y + 5.08 + idx * pin_pitch)
            px = round(x + w, 2)
            pin_blocks.append(
                f'\t\t(pin "{p.name}" {p.shape} (at {px} {py} 0)\n'
                f'\t\t\t(effects (font (size 1.016 1.016)) (justify right)) (uuid "{self._u("sp")}")\n'
                f"\t\t)"
            )
            net = port_nets.get(p.name, "NC")
            if net == "NC":
                wire_blocks.append(
                    f'\t(no_connect (at {px} {py}) (uuid "{self._u("snc")}"))'
                )
            else:
                wx = round(px + 5.08, 2)
                wire_blocks.append(
                    f'\t(wire (pts (xy {px} {py}) (xy {wx} {py})) (stroke (width 0) (type default)) (uuid "{self._u("sw")}"))'
                )
                self._emit_label(net, wx, py, "R")

        pins_str = "\n".join(pin_blocks)
        name_y = round(y - 1.5, 2)
        file_y = round(y + h + 1.5, 2)
        self.items.append(
            f"\t(sheet (at {x} {y}) (size {w} {h})\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n"
            f"\t\t(stroke (width 0.1524) (type solid))\n"
            f"\t\t(fill (color 0 0 0 0.0000))\n"
            f'\t\t(uuid "{sheet_uuid}")\n'
            f'\t\t(property "Sheetname" "{sheet_name}" (at {x} {name_y} 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
            f'\t\t(property "Sheetfile" "{sheet_file}" (at {x} {file_y} 0) (effects (font (size 1.016 1.016)) (justify left top)))\n'
            f"{pins_str}\n"
            f'\t\t(instances (project "{self.project_name}" (path "/{self.root_uuid}" (page "{page_num}"))))\n'
            f"\t)"
        )
        self.boxes.append(PlacedBox("sheet_body", sheet_name, x, y, x + w, y + h))
        self._record_text(
            f"sheet_name({sheet_name})",
            sheet_name,
            x,
            name_y,
            1.27,
            just_h="left",
            just_v="bottom",
        )
        self._record_text(
            f"sheet_file({sheet_name})",
            sheet_file,
            x,
            file_y,
            1.016,
            just_h="left",
            just_v="top",
        )
        self.items.extend(wire_blocks)

    def find_overlaps(self) -> list[str]:
        """Detect geometric overlaps between text boxes or text and bodies.

        Returns
        -------
        list of str
            Human-readable descriptions of every detected overlap.
        """
        issues: list[str] = []
        n = len(self.boxes)
        for i in range(n):
            a = self.boxes[i]
            for j in range(i + 1, n):
                b = self.boxes[j]
                if a.kind != "text" and b.kind != "text":
                    continue
                if a.x0 < b.x1 and a.x1 > b.x0 and a.y0 < b.y1 and a.y1 > b.y0:
                    issues.append(
                        f"{a.kind}:{a.label} ({a.x0:.1f},{a.y0:.1f})-({a.x1:.1f},{a.y1:.1f}) "
                        f"overlaps {b.kind}:{b.label} ({b.x0:.1f},{b.y0:.1f})-({b.x1:.1f},{b.y1:.1f})"
                    )
        return issues

    def render(self) -> str:
        embedded = build_symbol_entries(prefix=f"{LIB_NAME}:")
        return (
            f'(kicad_sch\n\t(version 20260306)\n\t(generator "blocke_eda")\n\t(generator_version "10.0")\n'
            f'\t(uuid "{self.root_uuid}")\n\t(paper "{self.paper}")\n'
            f'\t(title_block\n\t\t(title "{self.title}")\n\t\t(rev "{self.rev}")\n\t\t(comment 1 "{self.comment}")\n\t)\n'
            f"\t(lib_symbols\n{embedded}\n\t)\n"
            + "\n".join(self.items)
            + '\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
        )
