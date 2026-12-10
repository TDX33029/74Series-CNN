// Testbench: drive argmax_board over its serial port with the ten FC2 logits
// of one vector, and check that the index it answers equals the strict
// greater-than argmax.  Values are the REAL logits from dump_FC2LOG_0.hex.
`timescale 1ns/1ps

module tb_argmax;

    localparam integer CLK_HZ = 100_000_000;   // tb drives 100 MHz (#5)
    localparam integer BAUD   = 115200;
    localparam integer DIV    = CLK_HZ / BAUD;
    localparam integer BITNS  = 8681;          // ~1/115200 in ns

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg rx = 1'b1;
    wire tx;
    wire [9:0] led;

    always #5 clk = ~clk;                      // 100 MHz

    argmax_board #(.CLK_HZ(CLK_HZ), .BAUD(BAUD)) dut (
        .clk(clk), .rst_n(rst_n), .rx(rx), .tx(tx), .led(led)
    );

    // ---------------- UART byte sender (host -> board) ----------------
    task send_byte(input [7:0] b);
        integer k;
        begin
            rx = 1'b0;                          // start
            #(BITNS);
            for (k = 0; k < 8; k = k + 1) begin
                rx = b[k];
                #(BITNS);
            end
            rx = 1'b1;                          // stop
            #(BITNS);
        end
    endtask

    // ---------------- UART byte receiver (board -> host) ----------------
    reg [7:0] got_byte;
    task recv_byte(output [7:0] b);
        integer k;
        begin
            @(negedge tx);                      // start bit edge
            #(BITNS + BITNS/2);                 // centre of bit0
            for (k = 0; k < 8; k = k + 1) begin
                b[k] = tx;
                #(BITNS);
            end
            // we are now in the stop bit; wait for it to finish so the next
            // negedge is a real start bit
            #(BITNS/2);
        end
    endtask

    // ---------------- stimulus ----------------
    // real logits of vector 0 (from the ModelSim dump)
    integer lg [0:9];
    integer i, k;
    reg [7:0] bb;
    reg [7:0] crc;
    integer expect, got_idx;

    initial begin
        lg[0] =  40938;
        lg[1] = -53407;
        lg[2] =   -391;
        lg[3] = -18728;
        lg[4] = -14994;
        lg[5] =  -6004;
        lg[6] =  12234;
        lg[7] = -20241;
        lg[8] =   4479;
        lg[9] =  -3170;

        // strict greater-than argmax
        expect = 0;
        for (i = 1; i < 10; i = i + 1)
            if (lg[i] > lg[expect]) expect = i;

        $display("=== tb_argmax ===");
        $display("expected argmax = %0d", expect);

        repeat (10) @(posedge clk);
        rst_n = 1'b1;
        repeat (10) @(posedge clk);

        // ---- frame: SOF 'L' N data crc ----
        crc = 8'h00;
        send_byte(8'hA5);
        crc = crc ^ 8'h4C;      send_byte(8'h4C);
        crc = crc ^ 8'd10;      send_byte(8'd10);
        for (i = 0; i < 10; i = i + 1) begin
            for (k = 0; k < 4; k = k + 1) begin
                bb = (lg[i] >> (8*k)) & 8'hFF;
                crc = crc ^ bb;
                send_byte(bb);
            end
        end
        // ---- reply: 0x5A, IDX, CRC ----
        // The board is full duplex: it answers as soon as the CRC byte has
        // been decoded, which is ~4 us BEFORE this testbench has finished
        // shifting that byte out (the last 0.5 bit of its stop bit).  If we
        // waited for send_byte to return, we would enter recv_byte mid-frame,
        // catch the first falling edge of a DATA bit instead of the start
        // bit, and decode garbage (this exact mistake produced 0x2b).
        // So send the CRC and listen at the same time.
        fork
            send_byte(crc);
            recv_byte(bb);
        join
        if (bb !== 8'h5A) $display("FAIL: reply SOF = %02x", bb);
        recv_byte(bb);
        got_idx = bb;
        recv_byte(crc);
        if (crc !== (got_idx & 8'hFF)) $display("FAIL: reply CRC %02x", crc);

        $display("board argmax     = %0d", got_idx);
        if (got_idx == expect)
            $display("=== tb_argmax RESULT: PASS ===");
        else
            $display("=== tb_argmax RESULT: FAIL (want %0d got %0d) ===",
                     expect, got_idx);

        $display("led one-hot      = %b", led);
        $finish;
    end

    initial begin
        #50000000;
        $display("=== tb_argmax RESULT: FAIL (watchdog) ===");
        $finish;
    end

endmodule
