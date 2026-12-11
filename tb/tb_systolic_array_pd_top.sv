`timescale 1ns/1ps

// Pre-PnR functional check of the exact narrow-pin ASIC implementation top.
module tb_systolic_array_pd_top;
    logic clk = 0;
    always #5 clk = ~clk;
    logic rst_n = 0;
    logic weight_we = 0;
    logic [5:0] weight_addr = 0;
    logic [7:0] weight_wdata = 0;
    logic weight_commit = 0;
    logic activation_we = 0;
    logic [2:0] activation_lane = 0;
    logic [7:0] activation_wdata = 0;
    logic activation_launch = 0;
    logic [2:0] result_col = 0;
    wire [31:0] result_rdata;
    wire result_valid;

    systolic_array_pd_top dut (.*);

    integer weights [0:7][0:7];
    integer activations [0:7];
    integer checks = 0;
    integer scenario, row, col, cycles, expected;
    logic seen;

    task automatic reset_design;
        begin
            @(negedge clk);
            rst_n = 0;
            repeat (2) @(posedge clk);
            @(negedge clk);
            if (result_valid !== 1'b0 || result_rdata !== 32'b0)
                $fatal(1, "PD reset did not clear result state");
            rst_n = 1;
        end
    endtask

    initial begin
        reset_design();
        // Zero operands, asymmetric signed arithmetic, and INT8 extrema.
        for (scenario = 0; scenario < 3; scenario = scenario + 1) begin
            for (row = 0; row < 8; row = row + 1) begin
                activations[row] = scenario == 0 ? 0 :
                    (scenario == 1 ? row * 9 - 31 : (row % 2 ? 127 : -128));
                for (col = 0; col < 8; col = col + 1) begin
                    weights[row][col] = scenario == 0 ? 0 :
                        (scenario == 1 ? (row * 7 + col * 11) % 43 - 21 :
                        ((row + col) % 2 ? -128 : 127));
                    @(negedge clk);
                    weight_we = 1;
                    weight_addr = 6'(row * 8 + col);
                    weight_wdata = 8'(weights[row][col]);
                end
            end
            @(negedge clk);
            weight_we = 0;
            weight_commit = 1;
            @(negedge clk);
            weight_commit = 0;
            for (row = 0; row < 8; row = row + 1) begin
                activation_we = 1;
                activation_lane = 3'(row);
                activation_wdata = 8'(activations[row]);
                @(negedge clk);
            end
            activation_we = 0;

            // Keep each selected column fixed while observing its valid pulse.
            // Re-launching tests that committed weights persist across jobs.
            for (col = 0; col < 8; col = col + 1) begin
                expected = 0;
                for (row = 0; row < 8; row = row + 1)
                    expected = expected + activations[row] * weights[row][col];
                result_col = 3'(col);
                activation_launch = 1;
                @(negedge clk);
                activation_launch = 0;
                seen = 0;
                for (cycles = 0; cycles < 24; cycles = cycles + 1) begin
                    @(negedge clk);
                    if (result_valid === 1'b1) begin
                        if (seen)
                            $fatal(1, "duplicate valid: scenario=%0d col=%0d", scenario, col);
                        if ($signed(result_rdata) !== expected)
                            $fatal(1, "scenario=%0d col=%0d got=%0d expected=%0d",
                                   scenario, col, $signed(result_rdata), expected);
                        seen = 1;
                    end
                end
                if (!seen)
                    $fatal(1, "missing valid: scenario=%0d col=%0d", scenario, col);
                if ($signed(result_rdata) !== expected)
                    $fatal(1, "selected result did not persist after valid pulse");
                checks = checks + 1;
            end
            // Recovery must clear both staging registers and the array pipeline.
            reset_design();
        end
        $display("PASS: ASIC wrapper checked %0d signed/zero/boundary results and reset recovery", checks);
        $finish;
    end

    initial begin
        #100000;
        $fatal(1, "ASIC wrapper regression timed out");
    end
endmodule
