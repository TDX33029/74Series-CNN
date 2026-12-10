# Timing constraints for the B10 argmax board.
# The design runs off a single free-running oscillator; 50 MHz is what the
# EP4CE10F17 core boards carry.  Every path is a slow UART shift register, so
# there is a huge amount of margin (measured worst path ~11.8 ns => ~85 MHz).
create_clock -name clk -period 20.000 [get_ports {clk}]

# async inputs from the outside world
set_false_path -from [get_ports {rst_n}]
set_false_path -from [get_ports {rx}]
# the LED outputs are just a display of the latched index
set_false_path -to [get_ports {led[*]}]
set_false_path -to [get_ports {tx}]
