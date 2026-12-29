* bias_trim + locked cp: one instance, code swept, up and down
.include ../../../design/netlist/bias_trim.spice
.include ../../build/reuse/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/cp.spice
Vdd vdd 0 3.3
Vcode code 0 0
Vsel sel 0 0
Bup up 0 v=v(sel)*v(vdd)
Bdn dn 0 v=(1-v(sel))*v(vdd)
Bb0 b0 0 v=v(vdd)*(floor((v(code)+0.25)/1)-2*floor((v(code)+0.25)/2))
Bb1 b1 0 v=v(vdd)*(floor((v(code)+0.25)/2)-2*floor((v(code)+0.25)/4))
Bb2 b2 0 v=v(vdd)*(floor((v(code)+0.25)/4)-2*floor((v(code)+0.25)/8))
Iref0 vdd iref0 10u
X0 iref0 b2 b1 b0 ibp0 icp0 ibn0 icn0 vdd 0 bias_trim
Vibp0 pbp0 ibp0 0
Vicp0 pcp0 icp0 0
Vibn0 ibn0 pbn0 0
Vicn0 icn0 pcn0 0
Xcp0 up dn pbp0 pcp0 pbn0 pcn0 vo0 vdd 0 cp
Bvo0 vx0 0 v=0.3+0.5*(v(vdd)-0.7)
Vo0 vx0 vo0 0
