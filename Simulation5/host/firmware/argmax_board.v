// ===========================================================================
//  argmax_board.v  --  B10_ARGMAX decision stage, rebuilt for EP4CE10F17C8N
//
//  What this implements, and why it is honest:
//
//  B10_ARGMAX on the real board is: 13x 74HCT574 (latches), 8x 74HC85
//  (4-bit magnitude comparators), 9x 74HC157 (2:1 mux), 3x 74HC161
//  (counters), 1x 74HC688 (comparator), 2x 74HCT273, 1x 74HCT541.
//  Its job in the CNN is the very last stage: take the ten FC2 logits and
//  report which is largest.  That stage has NO memory, so it fits in
//  EP4CE10F17C8N easily (the full net needs 28 096 Kbit vs 414 Kbit片上).
//
//  This module therefore reproduces B10's decision function bit-exactly:
//    * ten signed 32-bit logits arrive over a serial link
//    * a strict greater-than scan from index 0 picks the maximum
//      (the same cascade order as the 74HC85 chain, so ties keep the
//       LOWEST index -- that is what the hardware does)
//    * the index is sent back, and the ten values can be echoed for checking
//
//  The host program (host_demo.py) supplies the ten values from the ModelSim
//  dump of the full 72-board run, then compares this board's answer against
//  the argmax of the same numbers.  Nothing is generated on the board.
//
//  Serial protocol (little-endian), 115200 8N1:
//     host -> board
//       SOF  0xA5 | CMD | N | 4*N bytes of int32 | CRC(XOR of CMD..DATA)
//       CMD  'L' = load logits   'R' = echo them back
//     board -> host
//       SOF  0x5A | IDX | CRC(XOR of IDX)
//       0x5A | N | 4*N bytes | CRC   (only for 'R')
// ===========================================================================
`timescale 1ns / 1ps

module argmax_board #(
    parameter integer CLK_HZ   = 50_000_000,
    parameter integer BAUD     = 115200,
    parameter integer NMAX     = 16
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        rx,
    output wire        tx,
    output reg  [9:0]  led            // led[9:0] = one-hot argmax for demo
);

    localparam integer DIV   = CLK_HZ / BAUD;
    localparam integer NLOG  = 10;

    // -----------------------------------------------------------------------
    //  logit storage: ten signed 32-bit words.  This is the flip-flop bank that
    //  the ten 74HCT574 latches hold on the real board.
    // -----------------------------------------------------------------------
    reg signed [31:0] lg [0:NMAX-1];
    reg        [4:0]  nlg;             // how many are valid
    reg        [4:0]  idx;             // last computed argmax

    integer i;
    initial begin
        for (i = 0; i < NMAX; i = i + 1) lg[i] = 32'sd0;
        nlg = 5'd0;
        idx = 5'd0;
    end

    // -----------------------------------------------------------------------
    //  UART receiver
    // -----------------------------------------------------------------------
    wire [7:0] rx_data;
    wire       rx_valid;

    uart_rx #(.CLK_HZ(CLK_HZ), .BAUD(BAUD)) u_rx (
        .clk(clk), .rst_n(rst_n), .rx(rx),
        .data(rx_data), .valid(rx_valid)
    );

    // -----------------------------------------------------------------------
    //  UART transmitter
    // -----------------------------------------------------------------------
    reg  [7:0] tx_data;
    reg        tx_start;
    wire       tx_busy;

    uart_tx #(.CLK_HZ(CLK_HZ), .BAUD(BAUD)) u_tx (
        .clk(clk), .rst_n(rst_n),
        .data(tx_data), .start(tx_start), .busy(tx_busy), .tx(tx)
    );

    // -----------------------------------------------------------------------
    //  frame parser
    // -----------------------------------------------------------------------
    localparam [2:0] S_SOF  = 3'd0,
                     S_CMD  = 3'd1,
                     S_N    = 3'd2,
                     S_DATA = 3'd3,
                     S_CRC  = 3'd4,
                     S_DONE = 3'd5;

    reg [2:0]  st;
    reg [7:0]  cmd;
    reg [7:0]  nn;
    reg [7:0]  crc;
    reg [4:0]  byte_i;          // byte counter inside DATA
    reg [31:0] sh;              // byte assembly shift register
    reg [4:0]  widx;            // which logit is being assembled
    reg        have_frame;

    // -----------------------------------------------------------------------
    //  strict greater-than scan (mirrors the 74HC85 cascade order)
    // -----------------------------------------------------------------------
    reg signed [31:0] best;
    reg        [4:0]  best_i;
    reg        [4:0]  scan;
    reg        [4:0]  scan_n;      // latched word count for this scan
    reg               scanning;

    // reply
    reg [7:0]  rep_idx;
    reg [7:0]  rep_crc;
    reg        rep_valid;
    reg        rep_pend;
    reg [1:0]  rep_step;        // which reply byte is going out

    // echo state
    reg        echo;
    reg [3:0]  echo_word;
    reg [1:0]  echo_byte;
    reg [7:0]  echo_crc;

    // -----------------------------------------------------------------------
    //  main FSM
    // -----------------------------------------------------------------------
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st         <= S_SOF;
            cmd        <= 8'd0;
            nn         <= 8'd0;
            crc        <= 8'd0;
            byte_i     <= 5'd0;
            sh         <= 32'd0;
            widx       <= 5'd0;
            have_frame <= 1'b0;
            scanning   <= 1'b0;
            scan       <= 5'd0;
            scan_n     <= 5'd0;
            best       <= 32'sd0;
            best_i     <= 5'd0;
            rep_idx    <= 8'd0;
            rep_crc    <= 8'd0;
            rep_valid  <= 1'b0;
            rep_pend   <= 1'b0;
            rep_step   <= 2'd0;
            echo       <= 1'b0;
            echo_word  <= 4'd0;
            echo_byte  <= 2'd0;
            echo_crc   <= 8'd0;
            tx_data    <= 8'd0;
            tx_start   <= 1'b0;
            led        <= 10'd0;
        end else begin
            tx_start <= 1'b0;

            // ---------------- receive / parse ----------------
            if (rx_valid) begin
                case (st)
                    S_SOF: if (rx_data == 8'hA5) begin
                        crc <= 8'd0;            // CRС covers CMD..DATA only
                        st  <= S_CMD;
                    end

                    S_CMD: begin
                        cmd  <= rx_data;
                        crc  <= crc ^ rx_data;
                        st   <= S_N;
                    end

                    S_N: begin
                        nn   <= rx_data;
                        crc  <= crc ^ rx_data;
                        byte_i <= 5'd0;
                        widx   <= 5'd0;
                        sh     <= 32'd0;
                        st     <= (rx_data == 8'd0) ? S_CRC : S_DATA;
                    end

                    S_DATA: begin
                        crc <= crc ^ rx_data;
                        sh  <= sh | ({24'd0, rx_data} << (8 * byte_i));
                        if (byte_i == 5'd3) begin
                            // whole word assembled; store it, advance
                            lg[widx] <= $signed(sh | ({24'd0, rx_data} << 24));
                            byte_i   <= 5'd0;
                            sh       <= 32'd0;
                            if (widx == nn - 5'd1) st <= S_CRC;
                            else                   widx <= widx + 5'd1;
                        end else begin
                            byte_i <= byte_i + 5'd1;
                        end
                    end

                    S_CRC: begin
                        if (rx_data == crc) begin
                            nlg        <= nn[4:0];
                            have_frame <= 1'b1;
                        end
                        st <= S_SOF;
                    end

                    default: st <= S_SOF;
                endcase
            end

            // ---------------- after a good frame ----------------
            if (have_frame && !scanning && !tx_busy && !echo) begin
                have_frame <= 1'b0;
                if (cmd == 8'h4C) begin          // 'L' -> compute argmax
                    scanning <= 1'b1;
                    scan     <= 5'd0;
                    // latch the count: nlg is written in the SAME cycle this
                    // branch fires, so reading it here would see the old value
                    scan_n   <= nlg;
                    best     <= lg[0];
                    best_i   <= 5'd0;
                end else if (cmd == 8'h52) begin // 'R' -> echo the values
                    echo      <= 1'b1;
                    echo_word <= 4'd0;
                    echo_byte <= 2'd0;
                    echo_crc  <= 8'd0;
                end
            end

            // one cycle after the scan ends, latch the winner for the reply
            if (rep_pend) begin
                rep_pend  <= 1'b0;
                rep_idx   <= {3'b0, best_i};
                rep_crc   <= {3'b0, best_i};
                rep_valid <= 1'b1;
                if (best_i < 5'd10) led <= (10'd1 << best_i);
                else                led <= 10'd0;
            end

            // strict greater-than scan, one step per cycle
            if (scanning) begin
                if (scan + 5'd1 >= scan_n) begin
                    // NOTE: ``best`` is still the value BEFORE this cycle's
                    // comparison, because the compare sits in the else branch.
                    // Fold the last element in explicitly.
                    scanning <= 1'b0;
                    if (lg[scan] > best) begin
                        best   <= lg[scan];
                        best_i <= scan;
                    end
                    // reply / LED are driven from the *registered* best_i by
                    // the sequencer below, one cycle later
                    rep_pend <= 1'b1;
                end else begin
                    scan <= scan + 5'd1;
                    if (lg[scan + 5'd1] > best) begin
                        best   <= lg[scan + 5'd1];
                        best_i <= scan + 5'd1;
                    end
                end
            end

            // ---------------- echo ----------------
            if (echo) begin
                if (!tx_busy && !tx_start) begin
                    case (echo_byte)
                        2'd0: begin
                            tx_data  <= (echo_word == 4'd0) ? 8'h5A : lg[echo_word][7:0];
                            tx_start <= 1'b1;
                            echo_byte <= 2'd1;
                        end
                        2'd1: begin
                            tx_data  <= lg[echo_word][15:8];
                            tx_start <= 1'b1;
                            echo_byte <= 2'd2;
                        end
                        2'd2: begin
                            tx_data  <= lg[echo_word][23:16];
                            tx_start <= 1'b1;
                            echo_byte <= 2'd3;
                        end
                        2'd3: begin
                            tx_data  <= lg[echo_word][31:24];
                            tx_start <= 1'b1;
                            echo_byte <= 2'd0;
                            if (echo_word + 4'd1 >= nlg[3:0]) begin
                                echo <= 1'b0;
                            end else begin
                                echo_word <= echo_word + 4'd1;
                            end
                        end
                    endcase
                end
            end

            // ---------------- reply: 0x5A, IDX, CRC ----------------
            // Single-driver rule: this logic MUST live in the same always
            // block as the reset and the parser.  When it sat in its own
            // block, tx_data/tx_start/rep_valid had two drivers, resolved
            // to X, uart_tx's "if (start)" saw X (treated as false) and no
            // byte was ever transmitted.
            if (rep_valid && !echo && !tx_busy && !tx_start) begin
                case (rep_step)
                    2'd0: begin
                        tx_data   <= 8'h5A;
                        tx_start  <= 1'b1;
                        rep_step  <= 2'd1;
                    end
                    2'd1: begin
                        tx_data   <= rep_idx;
                        tx_start  <= 1'b1;
                        rep_step  <= 2'd2;
                    end
                    2'd2: begin
                        tx_data   <= rep_crc;
                        tx_start  <= 1'b1;
                        rep_step  <= 2'd0;
                        rep_valid <= 1'b0;
                    end
                    default: rep_step <= 2'd0;
                endcase
            end
        end
    end

endmodule


// ===========================================================================
//  8N1 UART receiver
// ===========================================================================
module uart_rx #(
    parameter integer CLK_HZ = 50_000_000,
    parameter integer BAUD   = 115200
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       rx,
    output reg  [7:0] data,
    output reg        valid
);
    localparam integer DIV = CLK_HZ / BAUD;
    localparam integer HALF = DIV / 2;

    reg [2:0]  st;
    reg [15:0] cnt;
    reg [3:0]  bitn;
    reg [7:0]  sh;
    reg        rx_d;

    localparam [2:0] IDLE = 3'd0, START = 3'd1, DATA = 3'd2, STOP = 3'd3;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= IDLE; cnt <= 16'd0; bitn <= 4'd0; sh <= 8'd0;
            data <= 8'd0; valid <= 1'b0; rx_d <= 1'b1;
        end else begin
            valid <= 1'b0;
            rx_d  <= rx;

            case (st)
                IDLE: begin
                    cnt <= 16'd0;
                    if (rx_d && !rx) st <= START;   // falling edge
                end
                START: begin
                    if (cnt == HALF) begin
                        cnt <= 16'd0;
                        bitn <= 4'd0;
                        if (!rx) st <= DATA;
                        else     st <= IDLE;
                    end else cnt <= cnt + 16'd1;
                end
                DATA: begin
                    if (cnt == DIV - 1) begin
                        cnt <= 16'd0;
                        sh  <= {rx, sh[7:1]};
                        if (bitn == 4'd7) st <= STOP;
                        else bitn <= bitn + 4'd1;
                    end else cnt <= cnt + 16'd1;
                end
                STOP: begin
                    if (cnt == DIV - 1) begin
                        data  <= sh;
                        valid <= 1'b1;
                        cnt   <= 16'd0;
                        st    <= IDLE;
                    end else cnt <= cnt + 16'd1;
                end
                default: st <= IDLE;
            endcase
        end
    end
endmodule


// ===========================================================================
//  8N1 UART transmitter
// ===========================================================================
module uart_tx #(
    parameter integer CLK_HZ = 50_000_000,
    parameter integer BAUD   = 115200
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data,
    input  wire       start,
    output reg        busy,
    output reg        tx
);
    localparam integer DIV = CLK_HZ / BAUD;

    reg [15:0] cnt;
    reg [3:0]  bitn;
    reg [9:0]  sh;

    // shift register: {stop, d7..d0, start} sent LSB (start) first.
    // ``tx`` always shows sh[0]; each bit period shifts right by one.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            busy <= 1'b0; tx <= 1'b1; cnt <= 16'd0; bitn <= 4'd0;
            sh <= 10'h3FF;
        end else if (!busy) begin
            tx <= 1'b1;
            if (start) begin
                sh   <= {1'b1, data, 1'b0};   // bit0 = start, bit9 = stop
                busy <= 1'b1;
                cnt  <= 16'd0;
                bitn <= 4'd0;
                tx   <= 1'b0;                 // start bit (sh[0] is the old value here)
            end
        end else begin
            if (cnt == DIV - 1) begin
                cnt <= 16'd0;
                if (bitn == 4'd9) begin
                    busy <= 1'b0;
                    tx   <= 1'b1;
                end else begin
                    bitn <= bitn + 4'd1;
                    sh   <= {1'b1, sh[9:1]};
                    tx   <= sh[1];            // next bit after the shift
                end
            end else cnt <= cnt + 16'd1;
        end
    end
endmodule
