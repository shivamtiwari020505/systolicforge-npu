# OpenLane post-route STA must use the extracted clock tree, not ideal clocks.
# OpenSTA evaluates SDC commands individually, so info script is not a reliable
# way to locate this file. OpenLane exports the resolved PNR_SDC_FILE path.
source $::env(PNR_SDC_FILE)
set_propagated_clock [get_clocks clk]
