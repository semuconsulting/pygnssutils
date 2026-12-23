"""
rinex_globals.py

RINEX global constants, decodes and enumerations.

https://files.igs.org/pub/data/format/rinex305.pdf

Created on 6 Oct 2025

Let the record state that this was coded from scratch by semuadmin
without using LLMs to port an existing library (e.g. RTKLIB).

:author: semuadmin (Steve Smith)
:copyright: semuadmin © 2025
:license: BSD 3-Clause
"""

# pylint: disable=line-too-long

from datetime import datetime, timedelta, timezone

AREF = 26559710
BDS = "C"
BDT_LAG = timedelta(seconds=14)  # GPST = BDT + 14 s
BOD = "BOD"
CNAV = "CNAV"
CNV1 = "CNV1"
CNV2 = "CNV2"
COLWIDTH = 80
CONT = "\u2192"  # "→"
D1 = "D1"
D2 = "D2"
DATAWIDTH = 60
EOP = "EOP"
EPOCHMAX = datetime(9999, 12, 31, tzinfo=timezone.utc)
EPOCHMIN = datetime(1900, 1, 1, tzinfo=timezone.utc)
FDMA = "FDMA"
FNAV = "FNAV"
GAL = "E"
GLO = "R"
GLO_UTC = timedelta(hours=3)  # GLONASS time = UTC + 3 h
GPS = "G"
GPS_T0 = datetime(1980, 1, 6)  # a Sunday, start of GPS week 0
INAV = "INAV"
ION = "ION"
IRN = "I"
KLOB = "KLOBUCHAR"
L1CA = "L1CA"
L1OF = "L1OF"
L2OF = "L2OF"
LEAPS0 = datetime(1900, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
LNAV = "LNAV"
MET = "M"
MINOBS = 0
MIX = "M"
NAV = "N"
NEQUICK = "NEQUICK"
NMEA = "nmea"
OBS = "O"
OMEGADOTREF = -2.6e-9
PYRINEXCONV_VERSION = "0.3.0 Beta"
QZS = "J"
RINEX_CANCELLED = 2
RINEX_ERROR = 99
RINEX_NORECS = 1
RINEX_OK = 0
RINEX4 = "4.00"
RINEXVER_DEFAULT = "3.05"
RTCM3 = "rtcm3"
SBA = "S"
START = "STA"
STO = "STO"
TARGET = "TAR"
TIME_BEIDOU = "BDT"
TIME_GPS = "GPS"
TIME_UNDEFINED = "00U"
UBLOX = "u-blox"
UNKNOWN = 0.999999999999e09
WEEK = timedelta(weeks=1)

LEAP_DATES = [
    datetime(y, m, 1)
    for y, m in (
        (1981, 7),
        (1982, 7),
        (1983, 7),
        (1985, 7),
        (1988, 1),
        (1990, 1),
        (1991, 1),
        (1992, 7),
        (1993, 7),
        (1994, 7),
        (1996, 1),
        (1997, 7),
        (1999, 1),
        (2006, 1),
        (2009, 1),
        (2012, 7),
        (2015, 7),
        (2017, 1),
    )
]
"""UTC dates on which GPS-UTC increased by 1 s (update if a new one is announced)."""

RINEXTYPE = {OBS: "observation", NAV: "navigation", MET: "meteorology"}
"""RINEX File Types."""

# scaling factors
P1_D1 = 0.1
P2_N2 = 0.25  # 2**-2
P2_N3 = 0.125  # 2**-3
P2_N4 = 0.0625  # 2**-4
P2_N5 = 0.03125  # 2**-5
P2_N6 = 0.015625  # 2**-6
P2_N8 = 0.00390625  # 2**-8
P2_N9 = 0.001953125  # 2**-9
P2_N10 = 0.0009765625  # 2**-10
P2_N11 = 0.00048828125  # 2**-11
P2_N14 = 6.103515625e-05  # 2**-14
P2_N15 = 3.0517578125e-05  # 2**-15
P2_N16 = 1.52587890625e-05  # 2**-16
P2_N18 = 3.814697265625e-06  # 2**-18
P2_N19 = 1.9073486328125e-06  # 2**-19
P2_N20 = 9.5367431640625e-07  # 2**-20
P2_N21 = 4.76837158203125e-07  # 2**-21
P2_N22 = 2.384185791015625e-07  # 2**-22
P2_N23 = 1.1920928955078125e-07  # 2**-23
P2_N24 = 5.960464477539063e-08  # 2**-24
P2_N25 = 2.9802322387695312e-08  # 2**-25
P2_N26 = 1.4901161193847656e-08  # 2**-26
P2_N27 = 7.450580596923828e-09  # 2**-27
P2_N28 = 3.725290298461914e-09  # 2**-28
P2_N29 = 1.862645149230957e-09  # 2**-29
P2_N30 = 9.313225746154785e-10  # 2**-30
P2_N31 = 4.656612873077393e-10  # 2**-31
P2_N32 = 2.3283064365386963e-10  # 2**-32
P2_N33 = 1.1641532182693481e-10  # 2**-33
P2_N34 = 5.820766091346741e-11  # 2**-34
P2_N35 = 2.9103830456733704e-11  # 2**-35
P2_N37 = 7.275957614183426e-12  # 2**-37
P2_N38 = 3.637978807091713e-12  # 2**-38
P2_N39 = 1.8189894035458565e-12  # 2**-39
P2_N40 = 9.094947017729282e-13  # 2**-40
P2_N41 = 4.547473508864641e-13  # 2**-41
P2_N43 = 1.1368683772161603e-13  # 2**-43
P2_N44 = 5.684341886080802e-14  # 2**-44
P2_N46 = 1.4210854715202004e-14  # 2**-46
P2_N48 = 3.552713678800501e-15  # 2**-48
P2_N50 = 8.881784197001252e-16  # 2**-50
P2_N51 = 4.440892098500626e-16  # 2**-51
P2_N55 = 2.7755575615628914e-17  # 2**-55
P2_N57 = 6.938893903907228e-18  # 2**-57
P2_N59 = 1.734723475976807e-18  # 2**-59
P2_N60 = 8.673617379884035e-19  # 2**-60
P2_N66 = 1.3552527156068805e-20  # 2**-66
P2_N68 = 3.3881317890172014e-21  # 2**-68
P2_P3 = 8  # 2**3
P2_P4 = 16  # 2**4
P2_P8 = 256  # 2**8
P2_P9 = 512  # 2**9
P2_P11 = 2048  # 2**11
P2_P12 = 4096  # 2**12
P2_P14 = 16384  # 2**14
P2_P16 = 65536  # 2**16

RINEXDATASOURCE = {
    "R": "Receiver",
    "S": "Stream",
    "U": "Unknown",
}
"""RINEX Datasources."""

RINEXGNSSR = {
    GPS: "GPS",
    SBA: "SBS",
    GAL: "GAL",
    BDS: "BDS",
    "N": "N/A",
    QZS: "QZS",
    GLO: "GLO",
    IRN: "IRN",
    MIX: "MIXED",
}
"""RINEX GNSS Codes."""

RINEXOBSPREFIX = {
    "C": "Pseudo Range",
    "L": "Carrier Phase",
    "D": "Doppler Shift",
    "S": "Signal Strength",
}
"""RINEX Observation Code Prefixes."""

GNSS_FREQUENCIES = {
    "B1": 1561.098,
    "B1A": 1575.42,
    "B1C": 1575.42,
    "B2 (BDS-2)": 1207.140,
    "B2a": 1176.45,
    "B2a+B2b (BDS-3)": 1191.795,
    "B2b (BDS-3)": 1207.140,
    "B3": 1268.52,
    "B3A (BDS-3)": 1268.52,
    "E1": 1575.42,
    "E5(A+B)": 1191.795,
    "E5A": 1176.45,
    "E5B": 1207.140,
    "E6": 1278.75,
    "G1": 1602,  # + k*9/16,
    "G1a": 1600.995,
    "G2": 1246,  #  + k*7/16,
    "G2a": 1248.06,
    "G3": 1202.025,
    "L1": 1575.42,
    "L2": 1227.60,
    "L5": 1176.45,
    "L5S": 1176.45,
    "L6": 1278.75,
    "S": 2492.028,
}
"""
GNSS Signal Code -> Frequency Lookup.

- key is RINEX Frequency Band
- value is Frequency in kHz
"""

EVENT_TYPE = {
    0: "observation",
    1: "observation",
    2: "new site occupation",
    3: "site move event",
    4: "header records follow",
    5: "external event",
    6: "cycle slip",
}
"""RINEX Epoch Flag Description Lookup"""

RTCMRINEXGNSS = {
    "107": GPS,
    "108": GLO,
    "109": GAL,
    "110": SBA,
    "111": QZS,
    "112": BDS,
    "113": IRN,
}
"""
RTCM MSM code -> RINEX GNSS Code Lookup.

- key is msg.identity[0:3] where msg = RTCM MSM
- value is RINEX GNSS code ('GNSSR')
"""

UBXRINEXGNSS = {
    0: GPS,
    1: SBA,
    2: GAL,
    3: BDS,
    5: QZS,
    6: GLO,
    7: IRN,
}
"""
UBX GNSS code -> RINEX GNSS Code Lookup.

- key is msg.gnss where msg = UBX-RXM-RAWX
- value is RINEX GNSS code ('GNSSR')
"""

UBXRINEXOBSCODE = {
    (0, 0): "1C",  # GPS L1 C/A Legacy LNAV
    # (0, 1): "1S",  # GPS L1C D Data code CNV2 (not yet implemented by u-blox) *
    # (0, 2): "1L",  # GPS L1C P Pilot code CNV2 (not yet implemented by u-blox) *
    (0, 3): "2X",  # GPS L2C L Civil Long-length code CNAV
    (0, 4): "2X",  # GPS L2C M Civil Moderate code CNAV
    (0, 6): "5X",  # GPS L5 I In-phase code CNAV
    (0, 7): "5X",  # GPS L5 Q Quadrature code CNAV *
    (1, 0): "1C",  # SBA L1 C/A
    (2, 0): "1X",  # GAL E1_C *
    (2, 1): "1X",  # GAL E1 (E1_B) INAV
    (2, 3): "5X",  # GAL E5a (E5_aI) FNAV
    (2, 4): "5X",  # GAL E5_aQ *
    (2, 5): "7X",  # GAL E5_bI INAV *
    (2, 6): "7X",  # GAL E5_bQ *
    (2, 8): "6X",  # GAL E6 (E6_B) CNAV
    (2, 9): "6X",  # GAL E6_C *
    (3, 0): "2I",  # BDS B1I_D1 D1
    (3, 1): "2I",  # BDS B1I_D2 D2
    (3, 2): "7I",  # BDS B2I_D1 D1 *
    (3, 3): "7I",  # BDS B2I_D2 D2 *
    (3, 4): "6I",  # BDS B3I_D1 D1
    (3, 10): "6I",  # BDS B3I_D2 D2
    (3, 5): "1P",  # BDS B1_Cp *
    (3, 6): "1D",  # BDS B1C (B1_Cd) CNV1
    (3, 7): "5P",  # BDS B2_ap *
    (3, 8): "5D",  # BDS B2A (B2_ad) CNV2 *
    (5, 0): "1C",  # QZS L1_C/A LNAV
    (5, 1): "1Z",  # QZS L1_S
    (5, 4): "2X",  # QZS L2_CM CNAV
    (5, 5): "2X",  # QZS L2_CL
    (5, 8): "5X",  # QZS L5_I CNAV
    (5, 9): "5X",  # QZS L5_Q *
    (5, 12): "1B",  # QZS L1_CB CNV2 *
    (6, 0): "1C",  # GLO L1_OF
    (6, 2): "2C",  # GLO L2_OF
    (7, 0): "5A",  # IRN L5_A
}
"""
UBX Signal ID -> RINEX Observation Code Lookup. TODO CHECK THIS MAPPING!!!

- key is (msg.gnss, msg.sigId) where msg = UBX-RXM-RAWX or UBX-RXM-SFRBX
- value is RINEX Observation Code, minus prefix (see RINEXOBSPREFIX for appropriate prefix)

* - not implemented on ZED-X20 series
"""

UTCID = {
    0: "UTC(CRL)",
    1: "UTC(NIST)",
    2: "UTC(USNO)",
    3: "UTC(BIPM)",
    4: "UTC(GAL)",
    7: "N/A",
}
"""SBAS UTC Time Source Identifier."""

SBASPRN = {
    120: "EGNOS",  # Europe
    121: "EGNOS",
    122: "SPAN",  # SouthPAN - Australia/New Zealand
    123: "EGNOS",
    124: "SPAN",
    125: "SDCM",  # Russia
    126: "EGNOS",
    127: "GAGAN",  # India
    128: "GAGAN",
    129: "MSAS",  # Japan
    130: "BDSBAS",  # China
    131: "WAAS",  # USA
    132: "GAGAN",
    133: "WAAS",
    134: "KAAS",  # Korea
    135: "WAAS",
    136: "EGNOS",
    137: "MSAS",
    138: "WAAS",
    140: "SDCM",
    141: "SDCM",
    143: "BDSBAS",
    144: "BDSBAS",
    145: "BDSBAS",
    146: "BDSBAS",
    147: "NSAS",  # Africa
    148: "ASAL",  # Algeria
    158: "WAAS",
}
"""
SBAS PRN allocation.

NB: This is a dynamic mapping as PRNs transition
from allocated -> test -> operational -> decommissioned.

https://media.defense.gov/2019/Aug/01/2002165758/-1/-1/1/L1%20C-A%2026%20APR%2019.PDF
"""

RINEX_PHASE_ALIGNMENT = {
    (GPS, "L1C"): ("L1", "C/A", "REF"),
    (GPS, "L1S"): ("L1", "L1C-D", " L1C"),
    (GPS, "L1L"): ("L1", "L1C-P", " L1C"),
    (GPS, "L1X"): ("L1", "L1C-(D+P)", " L1C"),
    (GPS, "L1P"): ("L1", "P", " L1C"),
    (GPS, "L1W"): ("L1", "Z-tracking", " L1C"),
    (GPS, "L1N"): ("L1", "Codeless", " L1C"),
    (GPS, "L1R"): ("L1", "M (RMP)", "Restricted"),
    (GPS, "L2C"): (
        "L2",
        "C/A",
        "None/L2P",
    ),  # For Block II/IIA/IIR, None, For Block IIR-M/IIF/III,  L2P
    (GPS, "L2D"): ("L2", "Semi-codeless", "None"),
    (GPS, "L2S"): ("L2", "L2C(M)", " L2P"),
    (GPS, "L2L"): ("L2", "L2C(L)", " L2P"),
    (GPS, "L2X"): ("L2", "L2C(M+L)", " L2P"),
    (GPS, "L2P"): ("L2", "P", "REF"),
    (GPS, "L2W"): ("L2", "Z-tracking", "None"),
    (GPS, "L2N"): ("L2", "Codeless", "None"),
    (GPS, "L1R"): ("L2", "M (RMP)", "Restricted"),
    (GPS, "L5I"): ("L5", "I", "REF"),
    (GPS, "L5Q"): ("L5", "Q", " L5I"),
    (GPS, "L5X"): ("L5", "I+Q", " L5I"),
    (GLO, "L1C"): ("G1", "C/A", "REF"),
    (GLO, "L1P"): ("G1", "P", " L1C"),
    (GLO, "L4A"): ("G1a", "L1OCd", "REF"),
    (GLO, "L4B"): ("G1a", "L1OCp", "None"),
    (GLO, "L4X"): ("G1a", "L1OCd+ L1OCd", "None"),
    (GLO, "L2C"): ("G2", "C/A", "REF"),
    (GLO, "L2P"): ("G2", "P", " L2C"),
    (GLO, "L6A"): ("G2a", "L2CSI", "REF"),
    (GLO, "L6B"): ("G2a", "L2OCp", "None"),
    (GLO, "L6X"): ("G2a", "L2CSI+ L2OCp", "None"),
    (GLO, "L3I"): ("G3", "I", "REF"),
    (GLO, "L3Q"): ("G3", "Q", " L3I"),
    (GLO, "L3X"): ("G3", "I+Q", " L3I"),
    (GAL, "L1B"): ("E1", "B I/NAV OS/CS/SoL", "REF"),
    (GAL, "L1C"): ("E1", "C no data", " L1B"),
    (GAL, "L1X"): ("E1", "B+C", " L1B"),
    (GAL, "L5I"): ("E5A", "I", "REF"),
    (GAL, "L5Q"): ("E5A", "Q", " L5I"),
    (GAL, "L5X"): ("E5A", "I+Q", " L5I"),
    (GAL, "L7I"): ("E5B", "I", "REF"),
    (GAL, "L7Q"): ("E5B", "Q", " L7I"),
    (GAL, "L7X"): ("E5B", "I+Q", " L7I"),
    (GAL, "L8I"): ("E5(A+B)", "I", "REF"),
    (GAL, "L8Q"): ("E5(A+B)", "Q", " L8I"),
    (GAL, "L8X"): ("E5(A+B)", "I+Q", " L8I"),
    (GAL, "L6B"): ("E6", "B", "REF"),
    (GAL, "L6C"): ("E6", "C", " L6B"),
    (GAL, "L6X"): ("E6", "B+C", " L6B"),
    (QZS, "L1C"): ("L1", "C/A", "REF"),
    (QZS, "L1E"): ("L1", "C/B", "REF"),
    (QZS, "L1S"): ("L1", "L1C (D)", " L1C/L1E"),
    (QZS, "L1L"): ("L1", "L1C (P)", " L1C/L1E"),
    (QZS, "L1X"): ("L1", "L1C-(D+P)", " L1C/L1E"),
    (QZS, "L1Z"): ("L1", "L1S", "N/A"),
    (QZS, "L1B"): ("L1", "L1Sb", "N/A"),
    (QZS, "L2S"): ("L2", "L2C (M)", "REF"),
    (QZS, "L2L"): ("L2", "L2C (L)", " L2S"),
    (QZS, "L2X"): ("L2", "L2C (M+L)", " L2S"),
    (QZS, "L5I"): ("L5", "I", "REF"),
    (QZS, "L5Q"): ("L5", "Q", " L5I"),
    (QZS, "L5X"): ("L5", "I+Q", " L5I"),
    (QZS, "L5D"): ("L5S", "I", "REF"),
    (QZS, "L5P"): ("L5S", "Q", " L5D"),
    (QZS, "L5Z"): ("L5S", "I+Q", " L5D"),
    (QZS, "L6S"): ("L6", "L6D", "REF"),
    (QZS, "L6L"): ("L6", "L6P", "None"),
    (QZS, "L6X"): ("L6", "L6(D+P)", "None"),
    (QZS, "L6E"): ("L6", "L6E", "None"),
    (QZS, "L6Z"): ("L6", "L6(D+E)", "None"),
    (BDS, "L2I"): ("B1", "I", "REF"),
    (BDS, "L2Q"): ("B1", "Q", " L2I"),
    (BDS, "L2X"): ("B1", "I+Q", " L2I"),
    (BDS, "L1D"): ("B1C", "Data (D)", "REF"),
    (BDS, "L1P"): ("B1C", "Pilot(P)", " L1D"),
    (BDS, "L1X"): ("B1C", "D+P", " L1D"),
    (BDS, "L1S"): ("B1A", "Data (D)", "REF"),
    (BDS, "L1L"): ("B1A", "Pilot(P)", " L1S"),
    (BDS, "L1Z"): ("B1A", "D+P", " L1S"),
    (BDS, "L5D"): ("B2a", "Data (D)", "REF"),
    (BDS, "L5P"): ("B2a", "Pilot(P)", " L5D"),
    (BDS, "L5X"): ("B2a", "D+P", " L5D"),
    (BDS, "L7I"): ("B2 (BDS-2)", "I", "REF"),
    (BDS, "L7Q"): ("B2 (BDS-2)", "Q", " L7I"),
    (BDS, "L7X"): ("B2 (BDS-2)", "I+Q", " L7I"),
    (BDS, "L7D"): ("B2b (BDS-3)", "Data (D)", "REF"),
    (BDS, "L7P"): ("B2b (BDS-3)", "Pilot(P)", " L7D"),
    (BDS, "L7Z"): ("B2b (BDS-3)", "D+P", " L7D"),
    (BDS, "L8D"): ("B2a+B2b (BDS-3)", "Data (D)", "REF"),
    (BDS, "L8P"): ("B2a+B2b (BDS-3)", "Pilot(P)", " L8D"),
    (BDS, "L8X"): ("B2a+B2b (BDS-3)", "D+P", " L8D"),
    (BDS, "L6I"): ("B3", "I", "REF"),
    (BDS, "L6Q"): ("B3", "Q", " L6I"),
    (BDS, "L6X"): ("B3", "I+Q", " L6I"),
    (BDS, "L6D"): ("B3A (BDS-3)", "Data (D)", "REF"),
    (BDS, "L6P"): ("B3A (BDS-3)", "Pilot (P)", " L6D"),
    (BDS, "L6Z"): ("B3A (BDS-3)", "D+P", " L6D"),
    (IRN, "L1D"): ("L1", "D", "REF"),
    (IRN, "L1P"): ("L1", "P", " L1D"),
    (IRN, "L1X"): ("L1", "D+P", " L1D"),
    (IRN, "L5A"): ("L5", "A SPS", "REF"),
    (IRN, "L5B"): ("L5", "B RS(D)", "Restricted"),
    (IRN, "L5C"): ("L5", "C RS(P)", "None"),
    (IRN, "L5X"): ("L5", "B+C", " L5A"),
    (IRN, "L9A"): ("S", "A SPS", "REF"),
    (IRN, "L9B"): ("S", "B RS(D)", "Restricted"),
    (IRN, "L9C"): ("S", "C RS(P)", "None"),
    (IRN, "L9X"): ("S", "B+C", " L9A"),
}
"""
RINEX GNSS Code/Observation Code -> Signal and Phase Alignment Lookup.

- key is (RINEX GNSS Code, RINEX Carrier Phase Observation Code)
- value is (Frequency Band, Signal, Phase Alignment Frequency Band)
"""

EPHNAVTYPES = {
    (BDS, "B1C"): "CNV1",  # B1C
    (BDS, "B1I_GEO"): "D2",  # B1I
    (BDS, "B1I_MEOIGSO"): "D1",  # B1I
    (BDS, "B2a"): "CNV2",  # B2a
    (BDS, "B2b"): "CNV3",  # B2b
    (BDS, "B2I_GEO"): "D2",  # B2I
    (BDS, "B2I_MEOIGSO"): "D1",  # B2I
    (BDS, "B3I_GEO"): "D2",  # B3I
    (BDS, "B3I_MEOIGSO"): "D1",  # B3I
    (GAL, "E1"): "INAV",  # E1
    (GAL, "E5a"): "FNAV",  # E5a
    (GAL, "E5b"): "INAV",  # E5b
    (GLO, "L1 C/A"): "FDMA",  # L1 C/A
    (GLO, "L1OC"): "L1OC",  # L1OC
    (GLO, "L3OC"): "L3OC",  # L3OC
    (GPS, "L1 C/A"): "LNAV",  # L1 C/A
    (GPS, "L1C"): "CNV2",  # L1C
    (GPS, "L2C"): "CNAV",  # L2C
    (GPS, "L5"): "CNAV",  # L5
    (IRN, "L1"): "L1NV",  # L1
    (IRN, "L5/S SPS"): "LNAV",  #  IRN L5_A
    (QZS, "L1 C/A"): "LNAV",  # L1 C/A
    (QZS, "L1 C/B"): "LNAV",  # L1 C/B
    (QZS, "L1C"): "CNV2",  # L1C
    (QZS, "L2C"): "CNAV",  # L2C
    (QZS, "L5"): "CNAV",  # L5
    (SBA, "L1"): "SBAS",  # L1
}
"""
EPH Navigation Message Types.

- key is (RINEX GNSS Code, Signal Code)
"""

RINEX_METOBS = {
    "PR": "Pressure (mbar)",
    "TD": "Dry temperature (deg Celsius)",
    "HR": "Relative humidity (percent)",
    "ZW": "Wet zenith path delay (mm), (for WVR data)",
    "ZD": "Dry component of zen.path delay (mm)",
    "ZT": "Total zenith path delay (mm)",
    "WD": "Wind azimuth (deg) from where the wind blows",
    "WS": "Wind speed (m/s)",
    "RI": "Rain increment (1/10 mm): Rain accumulation since last measurement",
    "HI": "Hail indicator non-zero: Hail detected since last measurement",
}
"""RINEX Meteorology Observation Codes."""

_RTCM_ARP = (
    "1005",
    "1006",
)
"""List of RTCM ARP (antenna reference point) messages"""

_RTCM_NAV = (
    "1019",
    "1020",
    "1041",
    "1042",
    "1044",
    "1045",
    "1046",
)
"""List of RTCM NAV (ephemerides) messages"""

_RTCM_OBS = (
    "1074",
    "1075",
    "1076",
    "1077",
    "1074",
    "1075",
    "1076",
    "1077",
    "1084",
    "1085",
    "1086",
    "1087",
    "1094",
    "1095",
    "1096",
    "1097",
    "1104",
    "1105",
    "1106",
    "1107",
    "1114",
    "1115",
    "1116",
    "1117",
    "1124",
    "1125",
    "1126",
    "1127",
    "1134",
    "1135",
    "1136",
    "1137",
)
"""List of RTCM OBS (MSM) messages"""

_UBX_OBS = (533, 263)
_UBX_NAV = (531,)

_RTCM_NAV_WN = {
    "1019": (GPS, "DF009", "DF076"),
    "1020": (GLO, "DF038", None),  # Tk rather than WN
    "1041": (IRN, "DF516", "DF517"),
    "1042": (BDS, "DF488", "DF489"),
    "1044": (SBA, "DF429", None),
    "1045": (GAL, "DF252", "DF289"),
    "1046": (GAL, "DF252", "DF289"),
}
""" map of RTCM ephemerides message to PRN and WN (Week Number) """
