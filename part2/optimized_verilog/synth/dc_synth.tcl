# Simple synthesis script to use FreePDK/45nm libraries
# BOTTOM-UP VARIANT of the staff script: see "Synthesize Design" below. The rest is the staff script, plus
# extra report files at the end. The staff script as given (one flat compile) is kept as dc_synth_flat.tcl.
file mkdir reports
file mkdir netlist
remove_design -all
define_design_lib FreePDK_45nm -path "FreePDK_45nm"
set_host_options -max_cores 8

#####################
# Config Variables
#####################

#####################
# Path Variables
#####################
set SYN  /cad/synopsys/syn/M-2016.12-SP2/libraries/syn/
set OPENCELL_45 ./lib/

#####################
# Set Design Library
#####################
set link_library [list NangateOpenCellLibrary.db dw_foundation.sldb]
set target_library [list NangateOpenCellLibrary.db]
set synthetic_library [list  dw_foundation.sldb]
set dw_lib     $SYN
set sym_lib    $OPENCELL_45
set target_lib $OPENCELL_45
set search_path [list ./ ../rtl/  $dw_lib $target_lib $sym_lib ../params/ ]

###################
# Read Design
###################
set file_list [list \
    ./defines.sv \
    ../logical/buffer.sv \
    ../logical/controller.sv \
    ../logical/instruction_memory.sv \
    ../logical/processing_element.sv \
    ../logical/top.sv \
    ./macros/array.sv \
]
analyze -library FreePDK_45nm -format sverilog $file_list
elaborate ${DESIGN_TARGET} -architecture verilog -library FreePDK_45nm
link


##################################
# Constraints File
##################################
set CLK  "clk"
set RST  "rst_n"
create_clock $CLK -period $CLK_PERIOD
set_wire_load_model -name 1K_hvratio_1_4
set_wire_load_mode top
set_max_fanout 4.0 [get_ports "*" -filter {@port_direction != out} ]
set all_inputs_wo_rst_clk [remove_from_collection [remove_from_collection [all_inputs] [get_port $CLK]] [get_port $RST]]
set_input_delay -clock $CLK [ expr $CLK_PERIOD*3/4 ] $all_inputs_wo_rst_clk
set_driving_cell -lib_cell "INV_X1" -pin "ZN" [ get_ports "*" -filter {@port_direction == in} ]
set_input_delay -clock $CLK 0 instruction_count
set_max_area $TARGET_AREA
remove_driving_cell $RST
set_drive 0 $RST
set_dont_touch_network $RST


##########################################
# Synthesize Design (Optimize for Timing)
##########################################
# BOTTOM-UP FLOW (allowed if explained: staff, Ed #309, #336). The chip is N copies of one processing
# element plus a little control logic. Instead of optimizing N separate copies at once, this script
#   stage 1: synthesizes the processing element once, by itself, with the same clock, wire-load model
#            and input-delay rule (3/4 of the period on every input) that the staff script uses for top;
#   stage 2: synthesizes top with that result frozen (set_dont_touch), so all N instances are the same
#            netlist, and then writes the staff reports for the whole of top as usual.
# Everything measured (timing, area, power) is measured on top by the staff's own report commands.
#
# PE_GUARD: stage 1 aims at a clock this much shorter than CLK_PERIOD, so that small differences
#           between the PE alone and the PE inside top cannot leave a tiny violation inside the PE.
# GATE:     1 adds -gate_clock (automatic clock gating) to both compiles.
if {![info exists PE_GUARD]} { set PE_GUARD 0.03 }
if {![info exists GATE]}     { set GATE 0 }
set CU_OPTS "-retime -timing_high_effort_script"
if {$GATE} { append CU_OPTS " -gate_clock" }

# MEM2 is an empty box in synthesis, so nothing reads its inputs. Without this line the tool deletes
# it, and with it everything that only feeds it: the PEs' OUT logic and the write path (staff, Ed #297).
set_dont_touch [get_cells u_buffer/u_output_mem]

# ---- stage 1: the processing element by itself
set PE_DESIGN [get_object_name [get_designs processing_element*]]
current_design $PE_DESIGN
set PE_PERIOD [expr $CLK_PERIOD - $PE_GUARD]
create_clock $CLK -period $PE_PERIOD
set_wire_load_model -name 1K_hvratio_1_4
set_wire_load_mode top
set_max_fanout 4.0 [get_ports "*" -filter {@port_direction != out} ]
set pe_inputs_wo_rst_clk [remove_from_collection [remove_from_collection [all_inputs] [get_port $CLK]] [get_port $RST]]
set_input_delay -clock $CLK [ expr $PE_PERIOD*3/4 ] $pe_inputs_wo_rst_clk
set_driving_cell -lib_cell "INV_X1" -pin "ZN" [ get_ports "*" -filter {@port_direction == in} ]
set_max_area $TARGET_AREA
remove_driving_cell $RST
set_drive 0 $RST
set_dont_touch_network $RST
set_optimize_registers true -design $PE_DESIGN
eval compile_ultra $CU_OPTS
redirect "reports/pe_alone_timing" { report_timing -max_paths 20 -nworst 1 -significant_digits 4 }
redirect "reports/pe_alone_area"   { report_area }
redirect "reports/pe_alone_power"  { report_power -analysis_effort hi }
catch { redirect "reports/pe_alone_power_nets" { report_power -net -nworst 300 -sort_mode net_switching_power -nosplit } }
if {$GATE} { catch { redirect "reports/pe_alone_clock_gating" { report_clock_gating } } }

# ---- stage 2: top, with the processing element frozen
current_design ${DESIGN_TARGET}
link
set_dont_touch [get_designs $PE_DESIGN]
# No -retime here: the PEs are frozen, and what is left (controller, buffer) has no pipeline to rebalance.
# With -retime the tool still walks all N frozen PEs, which takes over an hour at 64 PEs.
set TOP_OPTS "-timing_high_effort_script"
if {$GATE} { append TOP_OPTS " -gate_clock" }
eval compile_ultra $TOP_OPTS


##########################
# Generate Reports 
##########################
redirect "reports/design_report" { report_design }
check_design
redirect "reports/design_check" {check_design }
report_area 
redirect "reports/area_report" { report_area }
report_area -hierarchy
redirect "reports/area_report_hier" { report_area -hierarchy }
report_power
redirect "reports/power_report" { report_power -analysis_effort hi }
report_timing
redirect "reports/timing_report_maxsm" { report_timing -significant_digits 4 }
report_qor
redirect "reports/qor_report" { report_qor }
check_error
redirect "reports/error_checking_report" { check_error }

###################################
# Save the Design DataBase
###################################
write -format verilog -hierarchy -output "netlist/top.mapped.v"

#Concise Results in a singular file
echo $CLK_PERIOD >> results.txt
sh cat reports/error_checking_report >> results.txt
sh grep -i slack reports/timing_report_maxsm >> results.txt
sh cat reports/power_report | grep Total >> results.txt
sh cat reports/power_report | grep Cell | grep Leakage >> results.txt
sh cat reports/area_report | grep Total | grep cell >> results.txt

# Extra reports for us; results.txt above does not use them. The 20 worst paths, each to a different
# endpoint (the staff report shows only the single worst one), and the area of each PE's insides.
catch { redirect "reports/timing_top20" { report_timing -max_paths 20 -nworst 1 -significant_digits 4 } }
catch { redirect "reports/power_report_hier" { report_power -analysis_effort hi -hierarchy -levels 1 -nosplit } }
catch { redirect "reports/power_nets" { report_power -net -nworst 300 -sort_mode net_switching_power -nosplit } }

exit 





