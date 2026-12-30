// SPDX-License-Identifier: GPL-3.0-or-later
// Mirror fetched bytes/addresses and use qualified QS to identify executed ESC.
// Event ordering/clock phase is an explicit adapter contract; see documentation.
`timescale 1ns/1ps
module palim8087_cpu_tracker #(parameter bit CPU_8088=1'b0)(
    input wire clk,initialize,cpu_step,
    input wire [1:0] queue_status,
    input wire fetch_valid,
    input wire [19:0] fetch_address,
    input wire [1:0] fetch_lanes,
    input wire [15:0] fetch_data,
    input wire read_valid,
    input wire [19:0] read_address,
    input wire [1:0] read_lanes,
    input wire [15:0] read_data,
    output wire command_valid,
    input wire command_ready,
    output reg [7:0] command_opcode,command_modrm,
    output reg [19:0] command_instruction_address,command_operand_address,
    output reg command_memory,
    output reg [15:0] command_first_word,
    output wire wait_decoded,
    output reg faulted,
    output wire [2:0] queue_count
);
    localparam [2:0] DEPTH=CPU_8088 ? 3'd4 : 3'd6;
    localparam [1:0] SCAN=0,MODRM=1,ADDRESS=2;
    reg [7:0] bytes[0:5];
    reg [19:0] addresses[0:5];
    reg [2:0] head,tail,count;
    reg [1:0] state,state_next,tail_left,tail_next,seed_count,seed_count_next;
    reg prefix,prefix_next,pending,pending_next,fault_next;
    reg [7:0] opcode,opcode_next,modrm,modrm_next;
    reg [19:0] instruction,instruction_next,operand,operand_next;
    reg [15:0] seed,seed_next;
    reg emit;
    wire enabled=cpu_step && !initialize && !faulted;
    wire flush=enabled && queue_status==2'b10;
    wire pop_request=enabled && (queue_status==2'b01 || queue_status==2'b11);
    wire pop=pop_request && count!=0;
    wire [7:0] byte_value=bytes[head];
    wire [19:0] byte_address=addresses[head];
    wire [1:0] push_count=!fetch_valid ? 2'd0 : fetch_lanes==3 ? 2'd2 : 2'd1;
    wire [3:0] updated_count={1'b0,count}+{2'b0,push_count}-(pop ? 4'd1 : 4'd0);
    wire bad_fetch=fetch_valid && (fetch_lanes==0 || (CPU_8088 ? fetch_lanes!=1 :
        (fetch_lanes[0] && fetch_address[0]) || (fetch_lanes==2 && !fetch_address[0])));
    wire queue_error=(pop_request && count==0) || updated_count>{1'b0,DEPTH} || bad_fetch;
    wire [1:0] read_size=read_lanes==3 ? 2'd2 : 2'd1;
    wire [7:0] read_first=read_lanes[0] ? read_data[7:0] : read_data[15:8];
    wire bad_read=read_lanes==0 || (CPU_8088 ? read_lanes!=1 :
        (read_lanes[0] && read_address[0]) || (read_lanes==2 && !read_address[0]));
    function automatic [2:0] advance(input [2:0] value);
        advance=value==DEPTH-3'd1 ? 3'd0 : value+3'd1;
    endfunction
    function automatic is_prefix(input [7:0] value);
        is_prefix=value==8'h26 || value==8'h2e || value==8'h36 || value==8'h3e ||
            value==8'hf0 || value==8'hf2 || value==8'hf3;
    endfunction
    assign queue_count=count;
    assign command_valid=pending && !faulted && !initialize;
    assign wait_decoded=pop && !queue_error && !flush && state==SCAN &&
        (queue_status==1 || prefix) && byte_value==8'h9b;
    always @*begin
        state_next=state;tail_next=tail_left;seed_count_next=seed_count;prefix_next=prefix;
        opcode_next=opcode;modrm_next=modrm;instruction_next=instruction;operand_next=operand;seed_next=seed;
        pending_next=pending && !command_ready;fault_next=faulted;emit=0;
        if(enabled)begin
            if(flush)begin state_next=SCAN;tail_next=0;seed_count_next=0;prefix_next=0;end
            else if(queue_error)fault_next=1;
            else begin
                if(pop)begin
                    case(state)
                        SCAN: if(queue_status==1 || prefix)begin
                            prefix_next=is_prefix(byte_value);
                            if(byte_value[7:3]==5'b11011)begin
                                opcode_next=byte_value;instruction_next=byte_address;state_next=MODRM;
                            end
                        end
                        MODRM: begin
                            if(queue_status!=3)fault_next=1;
                            else begin
                                modrm_next=byte_value;prefix_next=0;seed_next=0;seed_count_next=0;
                                if(byte_value[7:6]==3)begin state_next=SCAN;emit=1;end
                                else begin
                                    state_next=ADDRESS;
                                    tail_next=byte_value[7:6]==2 || (byte_value[7:6]==0 && byte_value[2:0]==6) ? 2'd2 :
                                        byte_value[7:6]==1 ? 2'd1 : 2'd0;
                                end
                            end
                        end
                        ADDRESS:begin
                            if(queue_status!=3 || tail_left==0)fault_next=1;
                            else tail_next=tail_left-2'd1;
                        end
                        default:fault_next=1;
                    endcase
                end
                // Supports completion concurrent with ModR/M or final displacement.
                if(read_valid && state_next==ADDRESS)begin
                    if(bad_read || seed_count_next==2)fault_next=1;
                    else if(seed_count_next==0)begin
                        operand_next=read_address;seed_next={read_size==2 ? read_data[15:8] : 8'd0,read_first};seed_count_next=read_size;
                    end else if(read_address!=operand_next+20'd1 || read_size!=1)fault_next=1;
                    else begin seed_next[15:8]=read_first;seed_count_next=2;end
                end
                if(state_next==ADDRESS && tail_next==0 && seed_count_next==2)begin state_next=SCAN;emit=1;end
                if(emit)begin
                    if(pending_next)fault_next=1;
                    else pending_next=1;
                end
            end
        end
    end
    always @(posedge clk)begin
        if(initialize)begin
            head<=0;tail<=0;count<=0;state<=SCAN;tail_left<=0;seed_count<=0;prefix<=0;pending<=0;faulted<=0;
            opcode<=0;modrm<=0;instruction<=0;operand<=0;seed<=0;
            command_opcode<=0;command_modrm<=0;command_instruction_address<=0;command_operand_address<=0;command_memory<=0;command_first_word<=0;
        end else begin
            state<=state_next;tail_left<=tail_next;seed_count<=seed_count_next;prefix<=prefix_next;pending<=pending_next;faulted<=fault_next;
            opcode<=opcode_next;modrm<=modrm_next;instruction<=instruction_next;operand<=operand_next;seed<=seed_next;
            if(emit && !fault_next)begin
                command_opcode<=opcode_next;command_modrm<=modrm_next;command_instruction_address<=instruction_next;
                command_memory<=modrm_next[7:6]!=3;
                command_operand_address<=modrm_next[7:6]!=3 ? operand_next : 20'd0;
                command_first_word<=modrm_next[7:6]!=3 ? seed_next : 16'd0;
            end
            if(flush)begin head<=0;tail<=0;count<=0;end
            else if(enabled && !queue_error)begin
                count<=updated_count[2:0];
                if(pop)head<=advance(head);
                if(fetch_valid)begin
                    bytes[tail]<=fetch_lanes[0] ? fetch_data[7:0] : fetch_data[15:8];addresses[tail]<=fetch_address;
                    if(push_count==2)begin
                        bytes[advance(tail)]<=fetch_data[15:8];addresses[advance(tail)]<=fetch_address+20'd1;tail<=advance(advance(tail));
                    end else tail<=advance(tail);
                end
            end
        end
    end
endmodule
