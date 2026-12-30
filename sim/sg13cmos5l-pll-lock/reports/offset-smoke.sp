* 30 ns smoke run of the base100 variant: the first UP and DN pulses (RECORD-003)
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib mos_tt
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.lib variants.lib base100
.include tb.sp
.param vc0=1.19
.temp 27
.control
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/cap_cmomi.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/r3_cmc.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/mosvar.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103_nqs.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103.osdi
set numdgt=12
tran 100p 30n 0 100p
meas tran up_rise when v(xpll.up)=1.65 rise=1
meas tran up_fall when v(xpll.up)=1.65 fall=1
meas tran dn_rise when v(xpll.dn)=1.65 rise=1
meas tran dn_fall when v(xpll.dn)=1.65 fall=1
let w_up = up_fall - up_rise
let w_dn = dn_fall - dn_rise
print w_up w_dn
.endc
.end
