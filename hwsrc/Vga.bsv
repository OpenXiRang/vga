package Vga;

import Vector::*;
import ConfigReg::*;
import RegIf::*;
import VgaRegs::*;

typedef struct {
  String profile;
} VgaCfg;

interface VgaIfc#(numeric type aw, numeric type dw, numeric type fbWords);
  interface RegIf#(aw, dw) regs;
  (* always_ready *) method Bool irq;
endinterface

module mkVga#(VgaCfg cfg)(VgaIfc#(aw, dw, fbWords))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 12, aw),
              Add#(_w0, 1, dw), Add#(_w1, 4, dw), Add#(_w2, 8, dw),
              Add#(_w3, 16, dw), Add#(_w4, 32, dw),
              Add#(_idx, TLog#(fbWords), 32));

  VgaRegsIfc#(aw, dw) r <- mkVgaRegs;

  Integer nFb = valueOf(fbWords);
  Bool isVirtGpu = (cfg.profile == "virtio_gpu");

  Vector#(fbWords, Reg#(Bit#(32))) fb <- replicateM(mkConfigReg(0));
  Vector#(16, Reg#(Bit#(8))) crtcR     <- replicateM(mkConfigReg(0));

  Reg#(Bit#(32)) vsyncCntR <- mkConfigReg(0);
  Reg#(Bit#(1))  irqR      <- mkConfigReg(0);

  Bit#(4) crIdx = r.crtc_idx[3:0];

  (* no_implicit_conditions, fire_when_enabled *)
  rule drive_regs;
    Bit#(16) nw16 = fromInteger(nFb);
    Bit#(32) modeTouch = zeroExtend(r.vbe_xres) ^ zeroExtend(r.vbe_yres)
                       ^ zeroExtend(r.vbe_bpp) ^ zeroExtend(r.vbe_enable)
                       ^ zeroExtend(r.dac_idx) ^ r.dac_data;
    r.arch_id_in(32'h0500_0006 | (modeTouch & 0));
    r.cap_in({ 15'b0, pack(isVirtGpu), nw16 });
    r.version_in(32'h0001_0000);
    r.crtc_rdata_in({ 24'b0, crtcR[crIdx] });
    r.irq_sts_in({ 31'b0, irqR });
    r.vbe_id_in(isVirtGpu ? 32'h5647_5055 : 32'h0000_B0C5);
    r.vsync_cnt_in(vsyncCntR);
  endrule

  interface RegIf regs;
    method ActionValue#(RegRsp#(dw)) access(RegReq#(aw, dw) req);
      Bit#(12) a = truncate(req.addr);
      if (a >= 12'h400 && a < 12'h800) begin
        Bit#(32) woff = zeroExtend(a[9:2]) + (zeroExtend(r.vbe_bank) << 6);
        Bit#(TLog#(fbWords)) idx = truncate(woff);
        Bool ok = (woff < fromInteger(nFb));
        if (req.write) begin
          if (ok) fb[idx] <= truncate(req.wdata);
          return RegRsp { rdata: 0, err: False };
        end else begin
          Bit#(32) rv = ok ? fb[idx] : 0;
          return RegRsp { rdata: zeroExtend(rv), err: False };
        end
      end else begin
        if (req.write) begin
          Bit#(32) v = truncate(req.wdata);
          if (a == 12'h004) crtcR[crIdx] <= v[7:0];
          else if (a == 12'h028 && v[0] == 1'b1) irqR <= 0;
          else if (a == 12'h040 && v[0] == 1'b1) begin
            vsyncCntR <= vsyncCntR + 1;
            irqR <= 1;
          end
        end
        let rsp <- r.regs.access(req);
        return rsp;
      end
    endmethod
  endinterface

  method Bool irq = ((irqR & r.irq_en_en) != 0);
endmodule

endpackage
