"""WRH-E01 axis controller: the board that drives the robot drive (cad/drive.py).

One source of truth for the schematic (gen_sch.py) and the board (gen_pcb.py): every part with its KiCad
library symbol, footprint, value, part number, the source of the choice, and every pin's net.

Function
- 24 V DC in (SEMI S2 class SELV supply), fuse, TVS (reverse polarity blows the fuse through the TVS).
- Three LMR36510 bucks (4.2-65 V in, 70 V abs. max.): 12 V gate drive for the DRV8412s, 5 V for the AksIM-2 encoders,
  3.3 V logic.
- STM32G474RE: TIM1 / TIM8 drive the theta-1 / theta-2 motors (sine or FOC), TIM2 the Z stepper, TIM15 the brake;
  OPAMP1..6 (PGA x32, outputs to the ADCs internally) amplify the 10 mOhm low-side shunt voltages (two shunts per BLDC,
  one per stepper bridge); SPI1 / SPI3 are the BiSS-C masters (MA clock 2 MHz); FDCAN1 to the host.
  OPAMP4 and OPAMP6 use each other's VOUT pad as input (PB11, PB12): this needs the internal output mode, which frees
  the VOUT pad (DS12288 section 3.18.4); confirm in RM0440 before release.
- Three DRV8412 (4 half bridges each): U2 = theta-1 motor (A, B, C) + Z brake (D); U3 = theta-2 motor (A, B, C) +
  spare (D); U4 = Z stepper (A-B, C-D full bridges).
- Two ADM3491E full-duplex RS-485 transceivers for BiSS-C (MA clock out, SLO data in), one TCAN332G for CAN FD.
- Z home and two overtravel inputs (Omron EE-SX672, NPN), bus voltage sense, three LEDs, SWD.

Pin functions of the MCU come from the KiCad symbol MCU_ST_STM32G4:STM32G474RETx (alternate functions generated
from ST data): see stm32g474r_pins.json and PINMAP below.
"""
from __future__ import annotations

PARTS = []          # dicts: ref, lib, fp, value, mpn, src, pins {num: net}


def part(ref, lib, fp, value, pins, mpn="", src="", dnp=False):
    PARTS.append({"ref": ref, "lib": lib, "fp": fp, "value": value, "pins": {str(k): v for k, v in pins.items()}, "mpn": mpn, "src": src})


R0402, R0603, R2512 = "Resistor_SMD:R_0402_1005Metric", "Resistor_SMD:R_0603_1608Metric", "Resistor_SMD:R_2512_6332Metric"
C0402, C0603, C0805, C1210 = ("Capacitor_SMD:C_0402_1005Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric",
                              "Capacitor_SMD:C_1210_3225Metric")
LIBR, LIBC, LIBCP, LIBL = "Device:R", "Device:C", "Device:C_Polarized", "Device:L"
_n = {"R": 0, "C": 0}


def R(value, a, b, fp=R0603, mpn="", src="design"):
    _n["R"] += 1
    part(f"R{_n['R']}", LIBR, fp, value, {1: a, 2: b}, mpn, src)


def C(value, a, b, fp=C0603, mpn="", src="design"):
    _n["C"] += 1
    part(f"C{_n['C']}", LIBC, fp, value, {1: a, 2: b}, mpn, src)


# ------------------------------------------------------------------------------------------------ MCU pin map
PINMAP = {   # pin: (net, function)
    42: ("PWM1_A", "TIM1_CH1"), 43: ("PWM1_B", "TIM1_CH2"), 44: ("PWM1_C", "TIM1_CH3"),
    38: ("PWM2_A", "TIM8_CH1"), 39: ("PWM2_B", "TIM8_CH2"), 40: ("PWM2_C", "TIM8_CH3"),
    12: ("PWM3_A", "TIM2_CH1"), 56: ("PWM3_B", "TIM2_CH2"), 30: ("PWM3_C", "TIM2_CH3"), 17: ("PWM3_D", "TIM2_CH4"),
    14: ("PWM_BRAKE", "TIM15_CH1"), 37: ("PWM_SPARE", "TIM15_CH2"),
    13: ("ISENS1_A", "OPAMP1_VINP"), 21: ("ISENS1_B", "OPAMP2_VINP"), 24: ("ISENS2_A", "OPAMP3_VINP"),
    33: ("ISENS2_B", "OPAMP4_VINP"), 11: ("ISENS3_AB", "OPAMP5_VINP"), 34: ("ISENS3_CD", "OPAMP6_VINP"),
    19: ("ENC1_MA", "SPI1_SCK"), 20: ("ENC1_SLO", "SPI1_MISO"), 52: ("ENC2_MA", "SPI3_SCK"), 53: ("ENC2_SLO", "SPI3_MISO"),
    45: ("CAN_RXD", "FDCAN1_RX"), 46: ("CAN_TXD", "FDCAN1_TX"),
    49: ("SWDIO", "SYS_JTMS-SWDIO"), 50: ("SWCLK", "SYS_JTCK-SWCLK"), 7: ("NRST", "NRST (PG10)"), 61: ("BOOT0", "BOOT0 (PB8)"),
    5: ("HSE_IN", "RCC_OSC_IN"), 6: ("HSE_OUT", "RCC_OSC_OUT"),
    8: ("RESET1", "GPIO out"), 9: ("RESET2", "GPIO out"), 10: ("RESET3", "GPIO out"),
    2: ("FAULT1", "GPIO in"), 3: ("FAULT2", "GPIO in"), 4: ("FAULT3", "GPIO in"),
    26: ("OTW1", "GPIO in"), 35: ("OTW2", "GPIO in"), 36: ("OTW3", "GPIO in"),
    22: ("IN_HOME", "GPIO in"), 23: ("IN_LIMU", "GPIO in"), 25: ("IN_LIMD", "GPIO in"),
    18: ("VBUS_SENSE", "ADC2_IN17"),
    41: ("LED_RUN", "GPIO out"), 51: ("LED_FAULT", "GPIO out"), 54: ("LED_CAN", "GPIO out"),
    1: ("+3V3", "VBAT"), 16: ("+3V3", "VDD"), 32: ("+3V3", "VDD"), 48: ("+3V3", "VDD"), 64: ("+3V3", "VDD"),
    15: ("GND", "VSS"), 31: ("GND", "VSS"), 47: ("GND", "VSS"), 63: ("GND", "VSS"),
    29: ("+3V3A", "VDDA"), 28: ("+3V3A", "VREF+"), 27: ("GND", "VSSA"),
}
MCU_NC = [p for p in range(1, 65) if p not in PINMAP]     # spare pins: no-connect flags on the schematic


def build():
    PARTS.clear()
    _n["R"], _n["C"] = 0, 0
    # -------------------------------------------------------------------------------------------- input
    part("J1", "Connector_Generic:Conn_01x02", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
         "24V IN", {1: "+24V_IN", 2: "GND"}, "Phoenix Contact MKDS 1,5/2-5,08", "design: 24 V DC, keyed plug")
    part("F1", "Device:Fuse", "Fuse:Fuse_2920_7451Metric", "5A slow", {1: "+24V_IN", 2: "+24V"}, "Littelfuse 2920L (hold 5 A) or equivalent",
         "design: bus current < 3 A (two motors at 30 rpm, stepper, logic)")
    part("D1", "Diode:SMAJ33A", "Diode_SMD:D_SMA", "SMAJ33A", {1: "+24V", 2: "GND"}, "Littelfuse SMAJ33A",
         "web summary of the Littelfuse SMAJ page (PDF not downloadable here): VR 33 V, VC 53.3 V; the Diodes SMBJ33A "
         "datasheet DS19002 gives the same VC; below the 65 V of the LMR36510 and the 70 V transient limit of the DRV8412")
    for k in range(3):
        part(f"C{_n['C'] + 1}", LIBCP, "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm", "100u 63V", {1: "+24V", 2: "GND"}, "Panasonic EEU-FR1J101 or equivalent",
             "design: bulk at each DRV8412")
        _n["C"] += 1
    # -------------------------------------------------------------------------------------------- power: three LMR36510
    for ref, out, rfbb, L, cout in (("U8", "+12V", "9.09k", "47u", "22u 25V"), ("U9", "+5V", "24.9k", "33u", "22u 16V"), ("U10", "+3V3", "43.2k", "22u", "22u 10V")):
        sw, bst, fb, vcc = f"{ref}_SW", f"{ref}_BST", f"{ref}_FB", f"{ref}_VCC"
        part(ref, "Regulator_Switching:LMR36510ADDA", "Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias",
             "LMR36510ADDA", {1: "GND", 2: "+24V", 3: "+24V", 4: f"{ref}_PG", 5: fb, 6: vcc, 7: bst, 8: sw, 9: "GND"}, "TI LMR36510ADDAR",
             "datasheet: SNVSBD7B, 4.2-65 V in (70 V abs. max.), 1 A, 400 kHz, VFB 1.0 V, tON-min 92 ns, EN tied to VIN")
        C("4.7u 100V", "+24V", "GND", C1210, src="datasheet: input capacitor near VIN")
        C("100n 100V", "+24V", "GND", C0603)
        C("100n", bst, sw, C0603, src="datasheet: BOOT capacitor")
        C("1u", vcc, "GND", C0603, src="datasheet: VCC capacitor")
        part(f"L{ref[1:]}", LIBL, "Inductor_SMD:L_Bourns-SRN8040_8x8.15mm", L, {1: sw, 2: out}, "Bourns SRN8040 series",
             "datasheet: 22 uH for 3.3 V at 400 kHz; 5 V / 12 V derived for 30 % ripple")
        R("100k", out, fb, src="datasheet: RFBT 100 k")
        R(rfbb, fb, "GND", src="datasheet: VOUT = 1 V (1 + RFBT / RFBB)")
        C(cout, out, "GND", C1210, src="design: 2 x 22 uF output")
        C(cout, out, "GND", C1210)
    C("1u", "+3V3A", "GND", C0603, src="design: VDDA filter")
    part("FB1", "Device:FerriteBead", "Inductor_SMD:L_0603_1608Metric", "600R@100MHz", {1: "+3V3", 2: "+3V3A"}, "Murata BLM18PG601SN1", "design: VDDA filter")
    # -------------------------------------------------------------------------------------------- MCU
    pins = {p: n for p, (n, _) in PINMAP.items()}
    part("U1", "MCU_ST_STM32G4:STM32G474RETx", "Package_QFP:LQFP-64_10x10mm_P0.5mm", "STM32G474RET6", pins, "ST STM32G474RET6",
         "datasheet: DS12288; pin functions from the KiCad symbol (ST data)")
    for _ in range(5):
        C("100n", "+3V3", "GND", C0402, src="design: one per VDD / VBAT pin")
    C("4.7u", "+3V3", "GND", C0805)
    C("100n", "+3V3A", "GND", C0402)
    C("100n", "NRST", "GND", C0402, src="design: NRST filter")
    R("10k", "BOOT0", "GND", R0402, src="design: boot from flash")
    part("Y1", "Device:Crystal", "Crystal:Crystal_SMD_5032-2Pin_5.0x3.2mm", "8MHz", {1: "HSE_IN", 2: "HSE_OUT"}, "ECS-80-12-30B or equivalent, CL 12 pF",
         "design: HSE 8 MHz for the PLL (170 MHz)")
    C("12p", "HSE_IN", "GND", C0402, src="design: load capacitors for CL 12 pF")
    C("12p", "HSE_OUT", "GND", C0402)
    part("J10", "Connector:Conn_ARM_JTAG_SWD_10", "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD", "SWD",
         {1: "+3V3", 2: "SWDIO", 3: "GND", 4: "SWCLK", 5: "GND", 6: "SWD_SWO", 7: "SWD_KEY", 8: "SWD_TDI", 9: "GND", 10: "NRST"}, "Samtec FTSH-105-01-L-DV-K",
         "standard: ARM Cortex 10-pin debug connector")
    # -------------------------------------------------------------------------------------------- DRV8412 x 3
    drv = {"U2": ("1", "M1_U", "M1_V", "M1_W", "BRAKE_N", "PWM1_A", "PWM1_B", "PWM1_C", "PWM_BRAKE"),
           "U3": ("2", "M2_U", "M2_V", "M2_W", "SPARE_OUT", "PWM2_A", "PWM2_B", "PWM2_C", "PWM_SPARE"),
           "U4": ("3", "Z_A1", "Z_A2", "Z_B1", "Z_B2", "PWM3_A", "PWM3_B", "PWM3_C", "PWM3_D")}
    for ref, (k, oa, ob, oc, od, pa, pb, pc, pd) in drv.items():
        if k == "3":
            gnd = {"A": "SH3_AB", "B": "SH3_AB", "C": "SH3_CD", "D": "SH3_CD"}
        else:
            gnd = {"A": f"SH{k}_A", "B": f"SH{k}_B", "C": "GND", "D": "GND"}
        bst = {x: f"U{ref[1:]}_BST_{x}" for x in "ABCD"}
        agnd = f"U{ref[1:]}_AGND"
        p = {1: "+12V", 2: "+12V", 3: "GND", 4: "GND", 5: pd, 6: f"RESET{k}", 7: pc, 8: agnd, 9: agnd, 10: agnd,
             11: f"U{ref[1:]}_VREG", 12: agnd, 13: "GND", 14: f"U{ref[1:]}_OCADJ", 15: pb, 16: f"RESET{k}", 17: pa,
             18: f"FAULT{k}", 19: "GND", 20: "GND", 21: f"OTW{k}", 22: "+12V", 23: "+12V", 24: bst["A"], 25: "GND",
             26: "+24V", 27: "+24V", 28: oa, 29: gnd["A"], 30: gnd["B"], 31: ob, 32: "+24V", 33: bst["B"], 34: bst["C"],
             35: "+24V", 36: oc, 37: gnd["C"], 38: gnd["D"], 39: od, 40: "+24V", 41: "+24V", 42: "GND", 43: bst["D"],
             44: "+12V", 45: "GND"}
        part(ref, "Driver_Motor:DRV8412", "Package_SO:HTSSOP-44-1EP_6.1x14mm_P0.635mm_EP5.2x14mm_Mask4.31x8.26mm_ThermalVias", "DRV8412",
             p, "TI DRV8412DDWR", "datasheet: SLES242H Table 4-2: M3 M2 M1 = 000, four half bridges with cycle-by-cycle "
             "current limit, PWM_x drives half bridge x (every PWM input must toggle, the brake too); NC pins to GND")
        for x, o in zip("ABCD", (oa, ob, oc, od)):
            C("100n 50V", bst[x], o, C0603, src="datasheet: bootstrap 33-220 nF")
        C("22u 25V", "+12V", "GND", C0805, "Murata GRM21BR61E226ME44", src="datasheet: SLES242H 2.1.2.3, VDD 22-47 uF + 0.1-1 uF")
        for _ in range(4):
            C("1u 25V", "+12V", "GND", C0603, src="design: GVDD / VDD decoupling")
        C("100n", f"U{ref[1:]}_VREG", agnd, C0603, src="datasheet: Table 4-1, VREG 0.1 uF to AGND")
        R("27k", f"U{ref[1:]}_OCADJ", agnd, src="datasheet: Table 4-1, OC_ADJ resistor to AGND, 24-200 k; 27 k = 9.7 A")
        R("1", agnd, "GND", R0603, src="datasheet: SLES242H 3.4.4 / 4.1.3, 1 ohm between AGND and GND")
        R("10k", f"RESET{k}", "GND", R0402, src="design: bridges off (Hi-Z) while the MCU is in reset; brake engaged")
        R("10k", f"FAULT{k}", "+3V3", R0402, src="design: open-drain pull-up")
        R("10k", f"OTW{k}", "+3V3", R0402)
        for _ in range(2):
            C("2.2u 100V", "+24V", "GND", C1210, src="design: PVDD decoupling at each PVDD pair")
        for _ in range(4):
            C("100n 100V", "+24V", "GND", C0603, src="datasheet: SLES242H 4.1.3, a ceramic capacitor at each PVDD_X pin")
    # shunts and amplifier bias: VINP = 63.4/64.4 Vsh + 3.3/64.4 V; PGA x32 -> 31.5 Vsh + 1.64 V (centred), +-5.2 A full scale
    for sh_net, amp in (("SH1_A", "ISENS1_A"), ("SH1_B", "ISENS1_B"), ("SH2_A", "ISENS2_A"), ("SH2_B", "ISENS2_B"),
                        ("SH3_AB", "ISENS3_AB"), ("SH3_CD", "ISENS3_CD")):
        R("0.01 1W", sh_net, "GND", R2512, "Vishay WSL2512R0100FEA",
          "datasheet: SLES242H 6.4, low-side shunt 10 mOhm or less; +-3 A -> +-30 mV, +-0.95 V after the PGA")
        R("1k", sh_net, amp, R0402, src="design: shunt to OPAMP input")
        R("63.4k", amp, "+3V3A", R0402, src="design: bias 51 mV, 1.64 V mid-scale at PGA gain 32 (DS12288 3.22)")
        C("1n", amp, "GND", C0402, src="design: 100 ns filter at the amplifier input")
    # -------------------------------------------------------------------------------------------- motor connectors
    part("J2", "Connector_Generic:Conn_01x04", "Connector_Phoenix_MC:PhoenixContact_MC_1,5_4-G-3.81_1x04_P3.81mm_Horizontal", "THETA1 MOTOR",
         {1: "M1_U", 2: "M1_V", 3: "M1_W", 4: "GND"}, "Phoenix Contact MC 1,5/4-G-3,81", "design: U V W + PE/shield")
    part("J3", "Connector_Generic:Conn_01x04", "Connector_Phoenix_MC:PhoenixContact_MC_1,5_4-G-3.81_1x04_P3.81mm_Horizontal", "THETA2 MOTOR",
         {1: "M2_U", 2: "M2_V", 3: "M2_W", 4: "GND"}, "Phoenix Contact MC 1,5/4-G-3,81", "design")
    part("J4", "Connector_Generic:Conn_01x06", "Connector_Phoenix_MC:PhoenixContact_MC_1,5_6-G-3.81_1x06_P3.81mm_Horizontal", "Z MOTOR + BRAKE",
         {1: "Z_A1", 2: "Z_A2", 3: "Z_B1", 4: "Z_B2", 5: "+24V", 6: "BRAKE_N"}, "Phoenix Contact MC 1,5/6-G-3,81",
         "design: brake coil between +24 V and DRV8412 U2 OUT_D (low side on = released)")
    part("J5", "Connector_Generic:Conn_01x02", "Connector_Phoenix_MC:PhoenixContact_MC_1,5_2-G-3.81_1x02_P3.81mm_Horizontal", "SPARE OUT",
         {1: "SPARE_OUT", 2: "GND"}, "Phoenix Contact MC 1,5/2-G-3,81", "design: spare half bridge")
    # -------------------------------------------------------------------------------------------- encoders (BiSS-C)
    for k, ref, j in (("1", "U5", "J6"), ("2", "U6", "J7")):
        part(ref, "Interface_UART:ADM3491ExR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", "ADM3491E",
             {1: f"{ref}_NC1", 2: f"ENC{k}_SLO", 3: "GND", 4: "+3V3", 5: f"ENC{k}_MA", 6: "GND", 7: "GND", 8: f"{ref}_NC8",
              9: f"MA{k}_P", 10: f"MA{k}_N", 11: f"SLO{k}_N", 12: f"SLO{k}_P", 13: "+3V3", 14: "+3V3"}, "Analog Devices ADM3491EARZ",
             "KiCad 7 symbol pinout; ADI datasheet not downloadable here (12 Mbps per the ADI selection table). Driver = MA "
             "clock, receiver = SLO data; MA 2 MHz: 8 m of cable without line-delay compensation (Renishaw L-9517-9665)")
        C("100n", "+3V3", "GND", C0402)
        R("120", f"SLO{k}_P", f"SLO{k}_N", R0603, src="design: line termination at the receiver")
        part(j, "Connector_Generic:Conn_01x06", "Connector_JST:JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical", f"ENCODER {k}",
             {1: "+5V", 2: "GND", 3: f"MA{k}_P", 4: f"MA{k}_N", 5: f"SLO{k}_P", 6: f"SLO{k}_N"}, "JST B6B-PH-K",
             "vendor: AksIM-2 BiSS-C, 4.5-5.5 V, 150 mA max")
    C("10u", "+5V", "GND", C0805, src="design: encoder supply at the connectors")
    # -------------------------------------------------------------------------------------------- CAN FD
    part("U7", "Interface_CAN_LIN:TCAN332G", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "TCAN332G",
         {1: "CAN_TXD", 2: "GND", 3: "+3V3", 4: "CAN_RXD", 5: "U7_NC5", 6: "CANL", 7: "CANH", 8: "U7_NC8"}, "TI TCAN332GD",
         "datasheet: SLLSEQ7F, 3.3 V, CAN FD to 5 Mbps (the plain TCAN332 is a 1 Mbps part); 100 nF at VCC")
    C("100n", "+3V3", "GND", C0402)
    for j in ("J8", "J9"):
        part(j, "Connector_Generic:Conn_01x03", "Connector_JST:JST_PH_B3B-PH-K_1x03_P2.00mm_Vertical", "CAN",
             {1: "CANH", 2: "CANL", 3: "GND"}, "JST B3B-PH-K", "design: CAN in / out, daisy chain")
    part("JP1", "Jumper:SolderJumper_2_Open", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", "TERM", {1: "CANH", 2: "CAN_TERM"},
         "", "design: 120 ohm termination at the end of the bus")
    R("120", "CAN_TERM", "CANL", R0603)
    # -------------------------------------------------------------------------------------------- inputs, sense, LEDs
    part("J11", "Connector_Generic:Conn_01x05", "Connector_Phoenix_MC:PhoenixContact_MC_1,5_5-G-3.81_1x05_P3.81mm_Horizontal", "Z SENSORS",
         {1: "+24V", 2: "GND", 3: "HOME_EXT", 4: "LIMU_EXT", 5: "LIMD_EXT"}, "Phoenix Contact MC 1,5/5-G-3,81",
         "vendor: Omron EE-SX672, 5-24 V, NPN open collector")
    for ext, inn in (("HOME_EXT", "IN_HOME"), ("LIMU_EXT", "IN_LIMU"), ("LIMD_EXT", "IN_LIMD")):
        R("10k", ext, "+3V3", R0402, src="design: pull-up for the NPN output")
        R("1k", ext, inn, R0402, src="design: series resistor")
        C("10n", inn, "GND", C0402, src="design: 10 us filter")
    R("100k", "+24V", "VBUS_SENSE", R0603, src="design: 24 V -> 1.53 V, clamp 53 V -> 3.37 V")
    R("6.8k", "VBUS_SENSE", "GND", R0603)
    C("100n", "VBUS_SENSE", "GND", C0402)
    for net, col, ref in (("LED_RUN", "green", "D2"), ("LED_FAULT", "red", "D3"), ("LED_CAN", "yellow", "D4")):
        part(ref, "Device:LED", "LED_SMD:LED_0603_1608Metric", col, {1: f"{ref}_K", 2: net}, "", "design: status LED")
        R("1k", f"{ref}_K", "GND", R0402)
    part("D5", "Device:LED", "LED_SMD:LED_0603_1608Metric", "green", {1: "D5_K", 2: "+3V3"}, "", "design: 3.3 V present")
    R("1k", "D5_K", "GND", R0402)
    for i in range(4):
        part(f"H{i + 1}", "Mechanical:MountingHole_Pad", "MountingHole:MountingHole_3.2mm_M3_Pad_Via", "M3", {1: "GND"}, "", "design: M3 to the box standoffs")
    return PARTS


NC_NETS = ("_PG", "_NC1", "_NC5", "_NC8", "SWD_SWO", "SWD_KEY", "SWD_TDI")   # pins left open (no-connect flags)


def is_nc(net):
    return net.endswith(NC_NETS)


def nets(parts=None):
    parts = parts or build()
    out = {}
    for p in parts:
        for pin, n in p["pins"].items():
            out.setdefault(n, []).append((p["ref"], pin))
    return out


if __name__ == "__main__":
    ps = build()
    ns = nets(ps)
    single = sorted(n for n, m in ns.items() if len(m) == 1 and not is_nc(n))
    print(len(ps), "parts,", len(ns), "nets; single-pin nets:", single)
