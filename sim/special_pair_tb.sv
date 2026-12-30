// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module special_pair_tb;
    wire context_next_write_valid;
    wire context_after_next_write_valid;
    wire [15:0] context_after_next_write_data;
    wire [15:0] context_next_write_data;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0,cpu_waiting=0;
    wire request_ready,response_valid;
    reg [7:0] request_opcode=0,request_modrm=0;
    reg [79:0] request_data=0;
    wire [1:0] response_code;
    wire response_numeric;
    wire [15:0] response_word,response_defined_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    wire response_cycles_saturated,response_memory_write;
    wire [79:0] response_memory_data;
    wire [3:0] response_memory_bytes;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    reg inspect_valid=0,inspect_response_ready=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    reg [2:0] inspect_slot=0,inspect_limb=0;
    wire [15:0] inspect_response_data;
    reg [79:0] inspected,physical[0:7];
    reg [751:0] image;
    reg [15:0] cw,old_cw,old_status,old_tags,old_status_mask;
    reg [2:0] old_top;
    reg [19:0] old_dp;
    reg monitor=0;
    reg [868:0] cases[0:65535];
    reg [15:0] pair_opcode;reg [79:0] pair_result;reg [3:0] pair_reads,pair_cc,pair_cm;reg [15:0] expected_sw,expected_mask;
    reg [4095:0] fixture_path;
    reg [1:0] expected_code;
    reg [5:0] expected_flags;
    reg expected_write;
    reg [15:0] expected_tags;
    integer count,reads=0,writes=0,replies=0;
    integer i=0,j,timeout,part,checks=0,word_number,pair_number,configuration,slot,logical_slot,ram_transactions=0;
    reg [5:0] initial_flags;
    reg [1:0] a_tag,b_tag;
    wire pointer_power_initialize=initialize;
    reg request_pointer_valid=0;
    reg [19:0] request_instruction_address=0,request_operand_address=0;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire [2:0] pointer_defined_mask;
    wire context_memory_write_valid,context_memory_read_ready,context_faulted;
    reg context_memory_write_ready=0,context_memory_read_valid=0;
    wire [15:0] context_memory_write_data;
    wire [5:0] context_memory_word_index;
    reg [15:0] context_memory_read_data=0;
    wire context_byte_valid,context_byte_write;
    wire [19:0] context_byte_address;
    wire [7:0] context_byte_write_data;
    wire context_byte_ready=1'b0,context_byte_error=1'b0;
    wire [7:0] context_byte_read_data=8'd0;
    palim8087_numeric_slice dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input string message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task finish_command(input [1:0] code,input [5:0] flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"response timeout");end
            require(response_code===code && response_exceptions===flags && !response_memory_write,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"single completion");
        end
    endtask
    task ordinary(input [15:0] bytes,input [79:0] data,input [5:0] flags);
        begin start_command(bytes,data);finish_command(0,flags);end
    endtask
    task inspect(input [2:0] slot);
        begin
            inspect_slot=slot;inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_limb=3'(part);inspect_valid=1;#1;require(inspect_ready,"idle inspection");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    function automatic [79:0] payload(input integer index);
        case(index%12)
            0:payload=0;
            1:payload=80'h80000000000000000000;
            2:payload=80'h3fffa000000000000000;
            3:payload=80'hbfff9000000000000000;
            4:payload=80'h7fff8000000000000000;
            5:payload=80'h7fffc000000000000123;
            6:payload=80'd1;
            7:payload=80'h00008000000000000000;
            8:payload=80'h3fff4000000000000000;
            9:payload=80'h40000000000000000000;
            10:payload=80'h7ffeffffffffffffffff;
            default:payload=80'hc0014000000000000001;
        endcase
    endfunction
    always @(posedge clk)if(monitor)begin
        if(dut.reading && dut.ram_request_ready && step_enable)reads=reads+1;
        if(dut.writing && dut.ram_request_ready && step_enable)begin
            require(expected_write,"no payload write for before-exception or excluded/zero path");
            require(dut.destination==old_top && dut.limb==3'(writes),"indefinite words target only ST0 in order");
            writes=writes+1;
        end
        if(dut.state==3 && dut.ram_response_valid && step_enable)replies=replies+1;
        if(expected_write && replies<5)begin
            require(tag_word==old_tags && status_word[5:0]==old_status[5:0] && !interrupt_pending && !response_valid,
                "metadata and I wait for five indefinite write replies");
            require((status_word&16'h4700)==(old_status&16'h4700) && (status_defined_mask&16'h4700)==(old_status_mask&16'h4700),
                "C2/raw CC qualification waits for all five payload replies");
        end
    end
    task restore_image;
        begin
            start_command(16'hdd26,0);context_memory_read_valid=1;
            for(word_number=0;word_number<47;word_number=word_number+1)begin
                context_memory_read_data=image[16*word_number +: 16];#1;timeout=0;
                while(!context_memory_read_ready)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"restore ready timeout");end
                require(context_memory_word_index==word_number,"restore order");tick();
            end
            context_memory_read_valid=0;finish_command(0,0);
            require(control_word==image[15:0] && status_word==image[31:16] && tag_word==image[47:32],"exact restored metadata");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",fixture_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>65536)$fatal(1,"fixture count");$readmemh(fixture_path,cases,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {image,pair_opcode,pair_result,expected_code,expected_flags,expected_write,pair_reads,pair_cc,pair_cm}=cases[i];
            old_top=image[29:27];cw=image[15:0];
            for(logical_slot=0;logical_slot<8;logical_slot=logical_slot+1)begin
                slot=(int'(old_top)+logical_slot)%8;physical[slot]=image[112+80*logical_slot+:80];
            end
            restore_image();old_cw=control_word;old_status=status_word;old_tags=tag_word;old_status_mask=status_defined_mask;old_dp=operand_address;
            request_pointer_valid=1;request_instruction_address=20'h30000+20'(i);request_operand_address=20'h99999;
            reads=0;writes=0;replies=0;monitor=1;start_command(pair_opcode,0);
            if(i%101==0)begin
                step_enable=0;repeat(3)begin tick();require(busy && !response_valid && tag_word==old_tags,"paused stack-fault path");end
                step_enable=1;
            end
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"stack result timeout");end
            require(response_numeric && response_code==expected_code && response_exceptions==expected_flags,"documented special pair policy");
            if(i%127==0)begin step_enable=0;repeat(3)begin tick();require(response_valid && !request_ready,"held stack reply");end;step_enable=1;end
            finish_command(expected_code,expected_flags);monitor=0;
            require(reads==pair_reads,"exact operand reads, ZERO/EMPTY shortcut before RAM");
            require(writes==(expected_write ? 5 : 0) && replies==writes,"exact five-word indefinite commit or no RAM traffic");
            expected_tags=old_tags;if(expected_write)expected_tags[2*old_top+:2]=2;
            require(control_word==old_cw && tag_word==expected_tags && stack_top==old_top,"CW/TOP/ST1 and all unrelated tags retained");
            expected_mask={1'b0,pair_cm[3],3'b0,pair_cm[2:0],8'd0};
            expected_sw=(old_status|{10'd0,expected_flags}|(expected_code==2 ? 16'h8080 : 16'd0));
            expected_sw=(expected_sw&~expected_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&expected_mask);
            require(status_word==expected_sw,$sformatf("raw SW got%04x expected%04x",status_word,expected_sw));
            require(status_defined_mask==((old_status_mask&~16'h4700)|expected_mask),"defined C2 and other raw CC follow the original response");
            require(interrupt_pending==(expected_code==2) && interrupt_pin==((expected_code==2)&&!cw[7]) && busy==(expected_code==2) && !dut.unused_execution_active,"IEM separates pending from interrupt pin");
            require(instruction_address==20'h30000+20'(i) && instruction_opcode==pair_opcode[10:0] && operand_address==old_dp,"register operation updates IP/opcode and preserves DP");
            for(j=0;j<8;j=j+1)begin
                inspect(3'(j));require(inspected==(expected_write && j==int'(old_top) ? pair_result : physical[j]),"all eight payloads exact");
            end
        end
        // Both new result paths: cancel before metadata or after a partial
        // payload write, then prove the fresh post-INIT value survives.
        for(pair_number=0;pair_number<4;pair_number=pair_number+1)begin
            pair_opcode=pair_number<2 ? 16'hd9fd : 16'hd9f8;
            cw=pair_number[0] ? 16'h03fe : 16'h03ff;
            image=0;image[15:0]=cw;image[31:16]=16'h3c00;image[47:32]=16'h8000;
            for(j=0;j<8;j=j+1)image[112+80*j+:80]=80'h3fff8000000000000000;
            image[112+:80]=pair_number<2 ? 80'h7fffc000000000000123 : 80'h7fff8000000000000000;
            restore_image();start_command(pair_opcode,0);timeout=0;
            if(!pair_number[0])begin
                while(!(dut.state==3 && dut.limb==2))begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"partial write cancellation target");end
            end else begin
                while(dut.state!=4)begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"pre-exception cancellation target");end
            end
            step_enable=0;repeat(2)tick();step_enable=1;ordinary(16'hdbe3,0,0);
            ordinary(16'hdb28,80'h4001a123456789abcdef,0);repeat(30)tick();
            require(!response_valid && !interrupt_pending && status_word[5:0]==0 && stack_top==7 && tag_word==16'h3fff,"INIT/new payload survives cancelled special pair");
            inspect(7);require(inspected==80'h4001a123456789abcdef,"no late special result corrupts fresh payload");
        end
        $display("PASS special pair: %0d checks, %0d cases",checks,count);$finish;
    end
endmodule
