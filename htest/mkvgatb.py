"""vga behavior testbench: verifies VBE ID/profile, mode config, banked framebuffer R/W, and scanout VSync IRQ."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
fb_words = int(k.get("fbWords", 64))
prof = str(k.get("profile", "bochs_vbe"))
exp_id = "32'h5647_5055" if prof == "virtio_gpu" else "32'h0000_B0C5"

txt = f'''package Vga{label}Tb;

import ConfigReg::*;
import RegIf::*;
import Vga::*;

(* synthesize *)
module mkVga{label}Tb(Empty);
  VgaIfc#(12, 32, {fb_words}) dut <- mkVga(VgaCfg {{ profile: "{prof}" }});
  Reg#(Bit#(12)) cyc <- mkConfigReg(0);
  Reg#(Bool) bad <- mkReg(False);

  rule tick;
    cyc <= cyc + 1;
    if (cyc > 1000) begin $display("TIMEOUT"); $finish(1); end
  endrule

  rule step (cyc >= 2 && cyc[0] == 0);
    Bool failNow = False;
    case (cyc >> 1)
      1: begin
        let x <- dut.regs.access(RegReq {{ addr: 12'hFF4, write: False, wdata: 0, wstrb: 4'hF }});
        if (x.rdata != 32'h0500_0006) begin $display("FAIL arch_id=%08h", x.rdata); failNow = True; end
      end
      2: begin
        let id <- dut.regs.access(RegReq {{ addr: 12'h100, write: False, wdata: 0, wstrb: 4'hF }});
        if (id.rdata != {exp_id}) begin $display("FAIL vbe_id=%08h", id.rdata); failNow = True; end
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 12'h104, write: True, wdata: 32'd1024, wstrb: 4'hF }});
      end
      4: begin
        let _ <- dut.regs.access(RegReq {{ addr: 12'h110, write: True, wdata: 32'h41, wstrb: 4'hF }});
      end
      5: begin
        // Write pixel at framebuffer offset 0x410 (word index 4)
        let _ <- dut.regs.access(RegReq {{ addr: 12'h410, write: True, wdata: 32'h00FF_8040, wstrb: 4'hF }});
      end
      6: begin
        let p <- dut.regs.access(RegReq {{ addr: 12'h410, write: False, wdata: 0, wstrb: 4'hF }});
        if (p.rdata != 32'h00FF_8040) begin $display("FAIL fb pixel=%08h", p.rdata); failNow = True; end
      end
      7: begin
        let _ <- dut.regs.access(RegReq {{ addr: 12'h020, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      8: begin
        let _ <- dut.regs.access(RegReq {{ addr: 12'h040, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      10: begin
        let c <- dut.regs.access(RegReq {{ addr: 12'h044, write: False, wdata: 0, wstrb: 4'hF }});
        if (c.rdata != 1 || !dut.irq) begin $display("FAIL vsync=%0d irq=%0d", c.rdata, dut.irq); failNow = True; end
      end
      11: begin
        let _ <- dut.regs.access(RegReq {{ addr: 12'h028, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      13: begin
        if (dut.irq) begin $display("FAIL irq_clr"); failNow = True; end
        if (bad || failNow) $finish(1);
        $display("PASS vga");
        $finish(0);
      end
    endcase
    if (failNow) bad <= True;
  endrule
endmodule
endpackage
'''
(out / f"Vga{label}Tb.bsv").write_text(txt, encoding="utf-8")
