// GENERATED -- sweep every hardware logit vector + edge cases through
// the argmax_board RTL.  Regenerate with work/gen_tb_argmax_all.py
`timescale 1ns/1ps

module tb_argmax_all;
    localparam integer CLK_HZ = 100000000;
    localparam integer BAUD   = 2000000;
    localparam integer BITNS  = 500;
    localparam integer NCASE  = 23;

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg rx = 1'b1;
    wire tx;
    wire [9:0] led;

    always #5 clk = ~clk;

    argmax_board #(.CLK_HZ(CLK_HZ), .BAUD(BAUD)) dut (
        .clk(clk), .rst_n(rst_n), .rx(rx), .tx(tx), .led(led));

    task send_byte(input [7:0] b);
        integer k;
        begin
            rx = 1'b0; #(BITNS);
            for (k = 0; k < 8; k = k + 1) begin rx = b[k]; #(BITNS); end
            rx = 1'b1; #(BITNS);
        end
    endtask

    reg [7:0] got_byte;
    task recv_byte(output [7:0] b);
        integer k;
        begin
            @(negedge tx);
            #(BITNS + BITNS/2);
            for (k = 0; k < 8; k = k + 1) begin b[k] = tx; #(BITNS); end
            #(BITNS/2);
        end
    endtask

    integer lg [0:9];
    integer i, k, c;
    reg [7:0] bb, crc;
    integer expect, got_idx;
    integer npass = 0, nfail = 0;

    task run_case(input integer cid, input integer exp);
        begin
            crc = 8'h00;
            send_byte(8'hA5);
            crc = crc ^ 8'h4C;  send_byte(8'h4C);
            crc = crc ^ 8'd10;  send_byte(8'd10);
            for (i = 0; i < 10; i = i + 1)
                for (k = 0; k < 4; k = k + 1) begin
                    bb = (lg[i] >> (8*k)) & 8'hFF;
                    crc = crc ^ bb;
                    send_byte(bb);
                end
            // full duplex: answer starts before the CRC byte finishes leaving
            fork
                send_byte(crc);
                recv_byte(bb);
            join
            if (bb !== 8'h5A) begin
                $display("  case %0d: FAIL reply SOF=%02x", cid, bb);
                nfail = nfail + 1;
            end else begin
                recv_byte(bb);
                got_idx = bb;
                recv_byte(crc);
                if (crc !== (got_idx & 8'hFF)) begin
                    $display("  case %0d: FAIL reply CRC", cid);
                    nfail = nfail + 1;
                end else if (got_idx !== exp) begin
                    $display("  case %0d: FAIL want %0d got %0d", cid, exp, got_idx);
                    nfail = nfail + 1;
                end else begin
                    npass = npass + 1;
                end
            end
        end
    endtask

    initial begin
        $display("=== tb_argmax_all : 23 cases ===");
        repeat (20) @(posedge clk);
        rst_n = 1'b1;
        repeat (20) @(posedge clk);

        // ---- case 0: v0 (hardware dump) -> argmax 0 ----
        lg[0] = 40938;
        lg[1] = -53407;
        lg[2] = -391;
        lg[3] = -18728;
        lg[4] = -14994;
        lg[5] = -6004;
        lg[6] = 12234;
        lg[7] = -20241;
        lg[8] = 4479;
        lg[9] = -3170;
        run_case(0, 0);

        // ---- case 1: v1 (hardware dump) -> argmax 1 ----
        lg[0] = -5327;
        lg[1] = 36780;
        lg[2] = -5280;
        lg[3] = -13082;
        lg[4] = 448;
        lg[5] = -20606;
        lg[6] = -2927;
        lg[7] = 1651;
        lg[8] = 5296;
        lg[9] = -14341;
        run_case(1, 1);

        // ---- case 2: v2 (hardware dump) -> argmax 2 ----
        lg[0] = 8265;
        lg[1] = 27546;
        lg[2] = 54299;
        lg[3] = 14067;
        lg[4] = -24472;
        lg[5] = -23602;
        lg[6] = -9398;
        lg[7] = -10985;
        lg[8] = 18191;
        lg[9] = -38300;
        run_case(2, 2);

        // ---- case 3: v3 (hardware dump) -> argmax 3 ----
        lg[0] = -13571;
        lg[1] = -22440;
        lg[2] = 7521;
        lg[3] = 21326;
        lg[4] = -8630;
        lg[5] = 13908;
        lg[6] = -18092;
        lg[7] = -15791;
        lg[8] = 17980;
        lg[9] = -15057;
        run_case(3, 3);

        // ---- case 4: v4 (hardware dump) -> argmax 4 ----
        lg[0] = -9059;
        lg[1] = -11123;
        lg[2] = -4213;
        lg[3] = -12613;
        lg[4] = 57379;
        lg[5] = -17313;
        lg[6] = 2100;
        lg[7] = 7775;
        lg[8] = 119;
        lg[9] = 19657;
        run_case(4, 4);

        // ---- case 5: v5 (hardware dump) -> argmax 5 ----
        lg[0] = -11555;
        lg[1] = -57806;
        lg[2] = -8658;
        lg[3] = -17455;
        lg[4] = -27384;
        lg[5] = 40134;
        lg[6] = 14788;
        lg[7] = -24092;
        lg[8] = 26148;
        lg[9] = -12798;
        run_case(5, 5);

        // ---- case 6: v6 (hardware dump) -> argmax 6 ----
        lg[0] = 6249;
        lg[1] = -31619;
        lg[2] = -25581;
        lg[3] = -26613;
        lg[4] = -12602;
        lg[5] = 15216;
        lg[6] = 53462;
        lg[7] = -30475;
        lg[8] = 17328;
        lg[9] = -35300;
        run_case(6, 6);

        // ---- case 7: v7 (hardware dump) -> argmax 7 ----
        lg[0] = 3383;
        lg[1] = -1387;
        lg[2] = 6803;
        lg[3] = 7847;
        lg[4] = -22323;
        lg[5] = -10309;
        lg[6] = -64545;
        lg[7] = 52472;
        lg[8] = -466;
        lg[9] = 6276;
        run_case(7, 7);

        // ---- case 8: v9 (hardware dump) -> argmax 8 ----
        lg[0] = 12602;
        lg[1] = -30304;
        lg[2] = -2592;
        lg[3] = -16748;
        lg[4] = 12851;
        lg[5] = -22054;
        lg[6] = 5884;
        lg[7] = -21177;
        lg[8] = 31060;
        lg[9] = 4483;
        run_case(8, 8);

        // ---- case 9: v10 (hardware dump) -> argmax 8 ----
        lg[0] = -4377;
        lg[1] = -31934;
        lg[2] = 1279;
        lg[3] = -5707;
        lg[4] = 10138;
        lg[5] = -5857;
        lg[6] = -2164;
        lg[7] = -2833;
        lg[8] = 27765;
        lg[9] = -1135;
        run_case(9, 8);

        // ---- case 10: v11 (hardware dump) -> argmax 8 ----
        lg[0] = -15493;
        lg[1] = -48610;
        lg[2] = 19009;
        lg[3] = 14641;
        lg[4] = -25380;
        lg[5] = 3863;
        lg[6] = -26122;
        lg[7] = -16983;
        lg[8] = 35502;
        lg[9] = -5026;
        run_case(10, 8);

        // ---- case 11: v12 (hardware dump) -> argmax 9 ----
        lg[0] = -30323;
        lg[1] = -21885;
        lg[2] = -1866;
        lg[3] = 10208;
        lg[4] = 15848;
        lg[5] = 5864;
        lg[6] = -39024;
        lg[7] = -6342;
        lg[8] = 13205;
        lg[9] = 35707;
        run_case(11, 9);

        // ---- case 12: v13 (hardware dump) -> argmax 8 ----
        lg[0] = -30656;
        lg[1] = -34033;
        lg[2] = -18229;
        lg[3] = -311;
        lg[4] = -5721;
        lg[5] = 2942;
        lg[6] = -9928;
        lg[7] = -23802;
        lg[8] = 50103;
        lg[9] = -2668;
        run_case(12, 8);

        // ---- case 13: v14 (hardware dump) -> argmax 9 ----
        lg[0] = -19489;
        lg[1] = -47144;
        lg[2] = -6289;
        lg[3] = 6120;
        lg[4] = 12976;
        lg[5] = -7404;
        lg[6] = -46326;
        lg[7] = 16227;
        lg[8] = 13572;
        lg[9] = 35379;
        run_case(13, 9);

        // ---- case 14: v15 (hardware dump) -> argmax 8 ----
        lg[0] = -14815;
        lg[1] = -23449;
        lg[2] = 10596;
        lg[3] = 10588;
        lg[4] = -24280;
        lg[5] = -9279;
        lg[6] = -19381;
        lg[7] = -43539;
        lg[8] = 44826;
        lg[9] = -11577;
        run_case(14, 8);

        // ---- case 15: all equal -> first wins -> argmax 0 ----
        lg[0] = 7;
        lg[1] = 7;
        lg[2] = 7;
        lg[3] = 7;
        lg[4] = 7;
        lg[5] = 7;
        lg[6] = 7;
        lg[7] = 7;
        lg[8] = 7;
        lg[9] = 7;
        run_case(15, 0);

        // ---- case 16: tie at top 3 and 8 -> argmax 1 ----
        lg[0] = 1;
        lg[1] = 9;
        lg[2] = 1;
        lg[3] = 1;
        lg[4] = 1;
        lg[5] = 1;
        lg[6] = 1;
        lg[7] = 1;
        lg[8] = 9;
        lg[9] = 1;
        run_case(16, 1);

        // ---- case 17: max at last index -> argmax 9 ----
        lg[0] = -5;
        lg[1] = -4;
        lg[2] = -3;
        lg[3] = -2;
        lg[4] = -1;
        lg[5] = 0;
        lg[6] = 1;
        lg[7] = 2;
        lg[8] = 3;
        lg[9] = 4;
        run_case(17, 9);

        // ---- case 18: all negative, max first -> argmax 0 ----
        lg[0] = -1;
        lg[1] = -2;
        lg[2] = -3;
        lg[3] = -4;
        lg[4] = -5;
        lg[5] = -6;
        lg[6] = -7;
        lg[7] = -8;
        lg[8] = -9;
        lg[9] = -10;
        run_case(18, 0);

        // ---- case 19: int32 extremes -> argmax 1 ----
        lg[0] = -2147483648;
        lg[1] = 2147483647;
        lg[2] = -1;
        lg[3] = 0;
        lg[4] = 5;
        lg[5] = 6;
        lg[6] = 7;
        lg[7] = 8;
        lg[8] = 9;
        lg[9] = 10;
        run_case(19, 1);

        // ---- case 20: int32 min everywhere but 9 -> argmax 9 ----
        lg[0] = -2147483648;
        lg[1] = -2147483648;
        lg[2] = -2147483648;
        lg[3] = -2147483648;
        lg[4] = -2147483648;
        lg[5] = -2147483648;
        lg[6] = -2147483648;
        lg[7] = -2147483648;
        lg[8] = -2147483648;
        lg[9] = -2147483647;
        run_case(20, 9);

        // ---- case 21: zero vs negatives -> argmax 0 ----
        lg[0] = 0;
        lg[1] = -1;
        lg[2] = -2;
        lg[3] = -3;
        lg[4] = -4;
        lg[5] = -5;
        lg[6] = -6;
        lg[7] = -7;
        lg[8] = -8;
        lg[9] = -9;
        run_case(21, 0);

        // ---- case 22: 0x7fffffff twice -> argmax 1 ----
        lg[0] = 1;
        lg[1] = 2147483647;
        lg[2] = 2;
        lg[3] = 2147483647;
        lg[4] = 3;
        lg[5] = 4;
        lg[6] = 5;
        lg[7] = 6;
        lg[8] = 7;
        lg[9] = 8;
        run_case(22, 1);

        $display("----------------------------------------------------------------");
        $display("RESULT: PASS=%0d FAIL=%0d of 23", npass, nfail);
        if (nfail == 0) $display("=== tb_argmax_all RESULT: PASS ===");
        else            $display("=== tb_argmax_all RESULT: FAIL ===");
        $finish;
    end

    initial begin
        #112000000;
        $display("=== tb_argmax_all RESULT: FAIL (watchdog) ===");
        $finish;
    end

endmodule
