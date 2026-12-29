* bias_trim + locked cp: start from all nodes at 0 V
.include ../../../design/netlist/bias_trim.spice
.include ../../build/reuse/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/cp.spice
Vdd vdd 0 pwl(0 0 10u 3.3)
Ven en 0 pwl(0 0 30u 0 31u 1)
Birefa0 vdd irefa0 i=10u*min(1,max(0,(v(vdd)-v(irefa0))/0.3))
Xa0 irefa0 0 0 0 ibpa0 icpa0 ibna0 icna0 vdd 0 bias_trim
Vibpa0 pbpa0 ibpa0 0
Vicpa0 pcpa0 icpa0 0
Vibna0 ibna0 pbna0 0
Vicna0 icna0 pcna0 0
Xcpa0 0 0 pbpa0 pcpa0 pbna0 pcna0 voa0 vdd 0 cp
Bvoa0 voa0 0 v=min(v(vdd),1.5)
Birefa7 vdd irefa7 i=10u*min(1,max(0,(v(vdd)-v(irefa7))/0.3))
Xa7 irefa7 vdd vdd vdd ibpa7 icpa7 ibna7 icna7 vdd 0 bias_trim
Vibpa7 pbpa7 ibpa7 0
Vicpa7 pcpa7 icpa7 0
Vibna7 ibna7 pbna7 0
Vicna7 icna7 pcna7 0
Xcpa7 0 0 pbpa7 pcpa7 pbna7 pcna7 voa7 vdd 0 cp
Bvoa7 voa7 0 v=min(v(vdd),1.5)
Birefb0 vdd irefb0 i=v(en)*10u*min(1,max(0,(v(vdd)-v(irefb0))/0.3))
Xb0 irefb0 0 0 0 ibpb0 icpb0 ibnb0 icnb0 vdd 0 bias_trim
Vibpb0 pbpb0 ibpb0 0
Vicpb0 pcpb0 icpb0 0
Vibnb0 ibnb0 pbnb0 0
Vicnb0 icnb0 pcnb0 0
Xcpb0 0 0 pbpb0 pcpb0 pbnb0 pcnb0 vob0 vdd 0 cp
Bvob0 vob0 0 v=min(v(vdd),1.5)
Birefb7 vdd irefb7 i=v(en)*10u*min(1,max(0,(v(vdd)-v(irefb7))/0.3))
Xb7 irefb7 vdd vdd vdd ibpb7 icpb7 ibnb7 icnb7 vdd 0 bias_trim
Vibpb7 pbpb7 ibpb7 0
Vicpb7 pcpb7 icpb7 0
Vibnb7 ibnb7 pbnb7 0
Vicnb7 icnb7 pcnb7 0
Xcpb7 0 0 pbpb7 pcpb7 pbnb7 pcnb7 vob7 vdd 0 cp
Bvob7 vob7 0 v=min(v(vdd),1.5)
