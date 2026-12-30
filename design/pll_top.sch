v {xschem version=3.4.7 file_version=1.2
* sg13cmos5l-pll :: pll_top -- joins the six sg13g2-pll sub-blocks (issue #3) and bias_trim (issue #29).
* The six come from the commit pinned in reuse.lock.json; bias_trim is this repo's. None is drawn here.
* T2:T0 is the bias trim code (bias_trim B2:B0); B1:B0 stays the VCO band.
* Connectivity is by label. LOCK is active-low as drawn in the pinned lock_detector (sg13g2-pll#296).
}
G {}
K {}
V {}
S {}
E {}
C {ipin.sym} -600 -400 0 0 {name=p0 lab=REF}
C {ipin.sym} -600 -360 0 0 {name=p1 lab=P0}
C {ipin.sym} -600 -320 0 0 {name=p2 lab=P1}
C {ipin.sym} -600 -280 0 0 {name=p3 lab=P2}
C {ipin.sym} -600 -240 0 0 {name=p4 lab=P3}
C {ipin.sym} -600 -200 0 0 {name=p5 lab=P4}
C {ipin.sym} -600 -160 0 0 {name=p6 lab=P5}
C {ipin.sym} -600 -120 0 0 {name=p7 lab=B0}
C {ipin.sym} -600 -80 0 0 {name=p8 lab=B1}
C {ipin.sym} -600 -40 0 0 {name=p9 lab=T2}
C {ipin.sym} -600 0 0 0 {name=p10 lab=T1}
C {ipin.sym} -600 40 0 0 {name=p11 lab=T0}
C {iopin.sym} -600 80 0 0 {name=p12 lab=IREF}
C {opin.sym} -600 120 0 0 {name=p13 lab=CLK}
C {opin.sym} -600 160 0 0 {name=p14 lab=LOCK}
C {iopin.sym} -600 200 0 0 {name=p15 lab=VDD_PFD}
C {iopin.sym} -600 240 0 0 {name=p16 lab=VDD_CP}
C {iopin.sym} -600 280 0 0 {name=p17 lab=VDD_BIAS}
C {iopin.sym} -600 320 0 0 {name=p18 lab=VDD_VCO}
C {iopin.sym} -600 360 0 0 {name=p19 lab=VDD_DIV}
C {iopin.sym} -600 400 0 0 {name=p20 lab=VDD_LD}
C {iopin.sym} -600 440 0 0 {name=p21 lab=VSS}
C {iopin.sym} -600 480 0 0 {name=p22 lab=GND_VCO}
C {pfd.sym} 0 0 0 0 {name=XPFD}
C {lab_pin.sym} -40 -20 0 0 {name=l0 lab=REF}
C {lab_pin.sym} -40 20 0 0 {name=l1 lab=fb}
C {lab_pin.sym} 40 -20 0 1 {name=l2 lab=up}
C {lab_pin.sym} 40 20 0 1 {name=l3 lab=dn}
C {lab_pin.sym} -20 -80 0 0 {name=l4 lab=VDD_PFD}
C {lab_pin.sym} 20 80 0 1 {name=l5 lab=VSS}
C {cp.sym} 400 0 0 0 {name=XCP}
C {lab_pin.sym} 360 -100 0 0 {name=l6 lab=up}
C {lab_pin.sym} 360 -60 0 0 {name=l7 lab=dn}
C {lab_pin.sym} 360 -20 0 0 {name=l8 lab=IBP}
C {lab_pin.sym} 360 20 0 0 {name=l9 lab=ICP}
C {lab_pin.sym} 360 60 0 0 {name=l10 lab=IBN}
C {lab_pin.sym} 360 100 0 0 {name=l11 lab=ICN}
C {lab_pin.sym} 440 0 0 1 {name=l12 lab=vctrl}
C {lab_pin.sym} 380 -240 0 0 {name=l13 lab=VDD_CP}
C {lab_pin.sym} 420 240 0 1 {name=l14 lab=VSS}
C {loop_filter.sym} 800 0 0 0 {name=XLF}
C {lab_pin.sym} 780 -40 0 0 {name=l15 lab=vctrl}
C {lab_pin.sym} 820 40 0 1 {name=l16 lab=VSS}
C {vco.sym} 0 800 0 0 {name=XVCO}
C {lab_pin.sym} -40 760 0 0 {name=l17 lab=vctrl}
C {lab_pin.sym} -40 800 0 0 {name=l18 lab=B0}
C {lab_pin.sym} -40 840 0 0 {name=l19 lab=B1}
C {lab_pin.sym} 40 800 0 1 {name=l20 lab=CLK}
C {lab_pin.sym} -20 680 0 0 {name=l21 lab=VDD_VCO}
C {lab_pin.sym} 20 920 0 1 {name=l22 lab=GND_VCO}
C {divider_chain.sym} 400 800 0 0 {name=XDIV}
C {lab_pin.sym} 360 660 0 0 {name=l23 lab=CLK}
C {lab_pin.sym} 360 700 0 0 {name=l24 lab=CLK}
C {lab_pin.sym} 360 740 0 0 {name=l25 lab=P0}
C {lab_pin.sym} 360 780 0 0 {name=l26 lab=P1}
C {lab_pin.sym} 360 820 0 0 {name=l27 lab=P2}
C {lab_pin.sym} 360 860 0 0 {name=l28 lab=P3}
C {lab_pin.sym} 360 900 0 0 {name=l29 lab=P4}
C {lab_pin.sym} 360 940 0 0 {name=l30 lab=P5}
C {lab_pin.sym} 440 780 0 1 {name=l31 lab=fb}
C {lab_pin.sym} 440 820 0 1 {name=l32 lab=divout}
C {lab_pin.sym} 380 480 0 0 {name=l33 lab=VDD_DIV}
C {lab_pin.sym} 420 1120 0 1 {name=l34 lab=VSS}
C {lock_detector.sym} 800 800 0 0 {name=XLD}
C {lab_pin.sym} 760 780 0 0 {name=l35 lab=up}
C {lab_pin.sym} 760 820 0 0 {name=l36 lab=dn}
C {lab_pin.sym} 840 800 0 1 {name=l37 lab=LOCK}
C {lab_pin.sym} 780 720 0 0 {name=l38 lab=VDD_LD}
C {lab_pin.sym} 820 880 0 1 {name=l39 lab=VSS}
C {bias_trim.sym} 400 -600 0 0 {name=XBIAS}
C {lab_pin.sym} 340 -800 0 0 {name=l40 lab=IREF}
C {lab_pin.sym} 340 -760 0 0 {name=l41 lab=T2}
C {lab_pin.sym} 340 -720 0 0 {name=l42 lab=T1}
C {lab_pin.sym} 340 -680 0 0 {name=l43 lab=T0}
C {lab_pin.sym} 340 -640 0 0 {name=l44 lab=IBP}
C {lab_pin.sym} 340 -600 0 0 {name=l45 lab=ICP}
C {lab_pin.sym} 340 -560 0 0 {name=l46 lab=IBN}
C {lab_pin.sym} 340 -520 0 0 {name=l47 lab=ICN}
C {lab_pin.sym} 340 -480 0 0 {name=l48 lab=VDD_BIAS}
C {lab_pin.sym} 340 -440 0 0 {name=l49 lab=VSS}
