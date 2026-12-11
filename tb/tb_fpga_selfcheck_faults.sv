`timescale 1ns/1ps

// Negative coverage for the pipelined Basys3 button self-test. One C word is
// corrupted after the engine finishes and before readback, so the registered
// comparison must report FAIL; clean reruns must recompute C and PASS again.
module tb_fpga_selfcheck_faults;
    logic clk;
    logic reset_button;
    logic start_button;
    logic uart_rx;
    logic uart_tx;
    logic [15:0] leds;

    integer errors;
    integer cycles;

    systolicforge_fpga_uart_demo #(
        .UART_CLKS_PER_BIT(8),
        .ADDR_W(7),
        .IMEM_DEPTH(16)
    ) dut (
        .clk(clk),
        .reset_button(reset_button),
        .start_button(start_button),
        .uart_rx(uart_rx),
        .uart_tx(uart_tx),
        .leds(leds)
    );

    always #5 clk = ~clk;

    // corrupt_address < 0 runs the self-test without corruption.
    task automatic run_self_test(input integer corrupt_address,
                                 input logic expect_pass);
        begin
            start_button = 1'b1;
            repeat (3) @(posedge clk);
            start_button = 1'b0;
            wait (dut.self_active);

            if (corrupt_address >= 0) begin
                wait (dut.self_state_q == dut.SELF_CHECK);
                dut.u_engine.c_scratchpad[corrupt_address] =
                    dut.u_engine.c_scratchpad[corrupt_address] ^ 32'h1;
            end

            cycles = 0;
            while (dut.self_active && cycles < 3000) begin
                @(posedge clk);
                cycles = cycles + 1;
            end
            @(posedge clk);

            if (dut.self_active || (leds[0] !== expect_pass) ||
                (leds[1] !== !expect_pass)) begin
                $display("ERROR: corrupt=%0d expected pass=%0b, leds=%h",
                         corrupt_address, expect_pass, leds);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        clk = 1'b0;
        reset_button = 1'b1;
        start_button = 1'b0;
        uart_rx = 1'b1;
        errors = 0;

        repeat (4) @(posedge clk);
        reset_button = 1'b0;
        repeat (4) @(posedge clk);

        run_self_test(-1, 1'b1);
        run_self_test(0, 1'b0);
        run_self_test(-1, 1'b1);
        run_self_test(37, 1'b0);
        run_self_test(62, 1'b0);
        // The final sample is compared after the address walk ends.
        run_self_test(63, 1'b0);
        run_self_test(-1, 1'b1);

        if (errors == 0)
            $display("PASS: pipelined self-check detected first/middle/last C mismatches and recovered");
        else
            $display("FAIL: %0d self-check fault-injection error(s)", errors);
        $finish(errors != 0);
    end

endmodule
