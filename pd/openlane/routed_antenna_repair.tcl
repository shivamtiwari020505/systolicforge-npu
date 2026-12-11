# Post-route repair using the pinned OpenROAD revision's detailed-route support:
# https://github.com/The-OpenROAD-Project/OpenROAD/blob/edf00dff99f6c40d67a30c0e22a8191c5d2ed9d6/src/grt/src/GlobalRouter.cpp
# The input checkpoint precedes filler insertion. Original Classic extraction,
# antenna, connectivity, timing, DRC and LVS stages all run on the repaired views.
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb
set_thread_count $::env(DRT_THREADS)
set_propagated_clock [all_clocks]
source $::env(SCRIPTS_DIR)/openroad/common/dpl_cell_pad.tcl
source $::env(SCRIPTS_DIR)/openroad/common/set_routing_layers.tcl
source $::env(SCRIPTS_DIR)/openroad/common/set_layer_adjustments.tcl

set diode_master [lindex [split $::env(DIODE_CELL) "/"] 0]
set min_layer $::env(RT_MIN_LAYER)
set max_layer $::env(RT_MAX_LAYER)
if { [info exists ::env(DRT_MIN_LAYER)] } { set min_layer $::env(DRT_MIN_LAYER) }
if { [info exists ::env(DRT_MAX_LAYER)] } { set max_layer $::env(DRT_MAX_LAYER) }

check_antennas -report_file $::env(STEP_DIR)/antenna_before.rpt
set route_errors -1
for {set attempt 1} {$attempt <= 3 && [ant::antenna_violation_count] > 0} {incr attempt} {
    # Detailed-route repair requires one insertion iteration followed by routing.
    repair_antennas $diode_master -iterations 1 -ratio_margin $::env(GRT_ANTENNA_MARGIN)
    check_placement -verbose
    detailed_route \
        -bottom_routing_layer $min_layer -top_routing_layer $max_layer \
        -output_drc $::env(STEP_DIR)/repair_${attempt}.drc \
        -droute_end_iter $::env(DRT_OPT_ITERS) -or_seed 42 -verbose 1
    set route_errors [detailed_route_num_drvs]
    write_db $::env(STEP_DIR)/repair_${attempt}.odb
    check_antennas -report_file $::env(STEP_DIR)/antenna_after_${attempt}.rpt
}
utl::metric_int route__antenna_violation__count [ant::antenna_violation_count]
if { $route_errors >= 0 } { utl::metric_int route__drc_errors $route_errors }
write_views
if { [ant::antenna_violation_count] > 0 } {
    error "Antenna violations remain after three routed repair attempts"
}
if { $route_errors > 0 } {
    error "Routing DRC violations remain after antenna repair"
}
