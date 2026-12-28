* bias_trim + locked cp: all codes, VOUT swept, up and down
.include ../../../design/netlist/bias_trim.spice
.include ../../build/reuse/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/cp.spice
Vdd vdd 0 3.3
Vs s 0 0
Vsel sel 0 0
* sel=0: DN on (pump sinks). sel=1: UP on (pump sources).
Bup up 0 v=v(sel)*v(vdd)
Bdn dn 0 v=(1-v(sel))*v(vdd)
Iref0 vdd iref0 10u
X0 iref0 0 0 0 ibp0 icp0 ibn0 icn0 vdd 0 bias_trim
Vibp0 pbp0 ibp0 0
Vicp0 pcp0 icp0 0
Vibn0 ibn0 pbn0 0
Vicn0 icn0 pcn0 0
Xcp0 up dn pbp0 pcp0 pbn0 pcn0 vo0 vdd 0 cp
Bvo0 vx0 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo0 vx0 vo0 0
Iref1 vdd iref1 10u
X1 iref1 0 0 vdd ibp1 icp1 ibn1 icn1 vdd 0 bias_trim
Vibp1 pbp1 ibp1 0
Vicp1 pcp1 icp1 0
Vibn1 ibn1 pbn1 0
Vicn1 icn1 pcn1 0
Xcp1 up dn pbp1 pcp1 pbn1 pcn1 vo1 vdd 0 cp
Bvo1 vx1 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo1 vx1 vo1 0
Iref2 vdd iref2 10u
X2 iref2 0 vdd 0 ibp2 icp2 ibn2 icn2 vdd 0 bias_trim
Vibp2 pbp2 ibp2 0
Vicp2 pcp2 icp2 0
Vibn2 ibn2 pbn2 0
Vicn2 icn2 pcn2 0
Xcp2 up dn pbp2 pcp2 pbn2 pcn2 vo2 vdd 0 cp
Bvo2 vx2 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo2 vx2 vo2 0
Iref3 vdd iref3 10u
X3 iref3 0 vdd vdd ibp3 icp3 ibn3 icn3 vdd 0 bias_trim
Vibp3 pbp3 ibp3 0
Vicp3 pcp3 icp3 0
Vibn3 ibn3 pbn3 0
Vicn3 icn3 pcn3 0
Xcp3 up dn pbp3 pcp3 pbn3 pcn3 vo3 vdd 0 cp
Bvo3 vx3 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo3 vx3 vo3 0
Iref4 vdd iref4 10u
X4 iref4 vdd 0 0 ibp4 icp4 ibn4 icn4 vdd 0 bias_trim
Vibp4 pbp4 ibp4 0
Vicp4 pcp4 icp4 0
Vibn4 ibn4 pbn4 0
Vicn4 icn4 pcn4 0
Xcp4 up dn pbp4 pcp4 pbn4 pcn4 vo4 vdd 0 cp
Bvo4 vx4 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo4 vx4 vo4 0
Iref5 vdd iref5 10u
X5 iref5 vdd 0 vdd ibp5 icp5 ibn5 icn5 vdd 0 bias_trim
Vibp5 pbp5 ibp5 0
Vicp5 pcp5 icp5 0
Vibn5 ibn5 pbn5 0
Vicn5 icn5 pcn5 0
Xcp5 up dn pbp5 pcp5 pbn5 pcn5 vo5 vdd 0 cp
Bvo5 vx5 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo5 vx5 vo5 0
Iref6 vdd iref6 10u
X6 iref6 vdd vdd 0 ibp6 icp6 ibn6 icn6 vdd 0 bias_trim
Vibp6 pbp6 ibp6 0
Vicp6 pcp6 icp6 0
Vibn6 ibn6 pbn6 0
Vicn6 icn6 pcn6 0
Xcp6 up dn pbp6 pcp6 pbn6 pcn6 vo6 vdd 0 cp
Bvo6 vx6 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo6 vx6 vo6 0
Iref7 vdd iref7 10u
X7 iref7 vdd vdd vdd ibp7 icp7 ibn7 icn7 vdd 0 bias_trim
Vibp7 pbp7 ibp7 0
Vicp7 pcp7 icp7 0
Vibn7 ibn7 pbn7 0
Vicn7 icn7 pcn7 0
Xcp7 up dn pbp7 pcp7 pbn7 pcn7 vo7 vdd 0 cp
Bvo7 vx7 0 v=0.3+v(s)*(v(vdd)-0.7)
Vo7 vx7 vo7 0
