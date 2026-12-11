create_clock -name clk -period 20.000 [get_ports clk]
set_clock_uncertainty 0.25 [get_clocks clk]
# Clock-synchronous macro boundary budgets (ns); reset is synchronous too.
# OpenSTA collections are Tcl lists; remove_from_collection is not supported.
set timed_inputs [lsearch -all -inline -not -exact [all_inputs] [lindex [get_ports clk] 0]]
set_input_delay -max 2.0 -clock clk $timed_inputs
set_input_delay -min 0.2 -clock clk $timed_inputs
set_input_transition 0.1 $timed_inputs
set_output_delay -max 2.0 -clock clk [all_outputs]
set_output_delay -min 0.2 -clock clk [all_outputs]
# Explicit output load in the Sky130/OpenSTA capacitance unit (pF).
set_load 0.05 [all_outputs]
