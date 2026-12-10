`timescale 1ns/1ps
module tb_probe;
    localparam integer CLK_HZ = 100_000_000;
    localparam integer BAUD   = 115200;
    localparam integer BITNS  = 8681;

    reg clk = 0, rst_n = 0, rx = 1;
    wire tx;
    wire [9:0] led;
    always #5 clk = ~clk;

    argmax_board #(.CLK_HZ(CLK_HZ), .BAUD(BAUD)) dut (
        .clk(clk), .rst_n(rst_n), .rx(rx), .tx(tx), .led(led));

    task send_byte(input [7:0] b);
        integer k;
        begin
            rx = 1'b0; #(BITNS);
            for (k=0;k<8;k=k+1) begin rx = b[k]; #(BITNS); end
            rx = 1'b1; #(BITNS);
        end
    endtask

    integer lg [0:9];
    integer i, k;
    reg [7:0] bb, crc;

    initial begin
        lg[0]= 40938; lg[1]=-53407; lg[2]=  -391; lg[3]=-18728; lg[4]=-14994;
        lg[5]= -6004; lg[6]= 12234; lg[7]=-20241; lg[8]=  4479; lg[9]= -3170;

        // $monitor on the reply path
        $monitor("t=%0t st=%0d scan=%0d/%0d best=%0d bi=%0d rpend=%b rval=%b rstep=%0d txs=%b busy=%b tx=%b led=%b",
                 $time, dut.st, dut.scan, dut.scan_n, dut.best, dut.best_i,
                 dut.rep_pend, dut.rep_valid, dut.rep_step, dut.tx_start,
                 dut.tx_busy, tx, led);

        repeat (10) @(posedge clk);
        rst_n = 1'b1;
        repeat (10) @(posedge clk);

        crc = 0;
        send_byte(8'hA5);
        crc = crc ^ 8'h4C; send_byte(8'h4C);
        crc = crc ^ 8'd10; send_byte(8'd10);
        for (i=0;i<10;i=i+1)
            for (k=0;k<4;k=k+1) begin
                bb = (lg[i] >> (8*k)) & 8'hFF;
                crc = crc ^ bb;
                send_byte(bb);
            end
        send_byte(crc);
        #2000000;
        $finish;
    end
endmodule
