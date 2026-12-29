* VCO open loop: vco_ext
.param vsup=3.3 vc=1.5 b0on=0 b1on=0 sel=0
Vdd VDD_VCO 0 dc {vsup}
Vgnd GND_VCO 0 dc 0
Vc VCTRL 0 dc {vc}
Vb0 B0 0 dc {b0on*vsup}
Vb1 B1 0 dc {b1on*vsup}
Vsubs vsubs 0 dc 0
Vsub sub! 0 dc 0
.global sub! vsubs
.include 20261225-nodecap-klt06e558f0.sp
Xdut B0 B1 CLK GND_VCO VBN VBP VCTRL VDD_VCO XBIAS_VFIX XBIAS_dega XBIAS_degb XBIAS_n2s XBIAS_nb0 XBIAS_nb1 XBIAS_vb1 XBIAS_vb2 XBIAS_vfixmid XS1_nh XS1_nt XS2_nh XS2_nt XS3_nh XS3_nt XS4_nh XS4_nt XS5_nh XS5_nt bufmid ring1 ring2 ring3 ring4 ring5 pll_vco
.ic v(ring1)=3.0 v(ring2)=0 v(ring3)=3.0 v(ring4)=0 v(ring5)=0
