"""
rinex_conv_obs.py

RINEX Conversion Observation class.

Converts UBX RXM-RAWX or RTCM3 MSM messages to RINEX Observation text format.

Observation data comprises pseudorange, (carrier) phaserange, Doppler
shift and signal strength.

Created on 6 Oct 2025

Let the record state that this was coded from scratch by semuadmin
without using LLMs to port an existing library (e.g. RTKLIB).

:author: semuadmin (Steve Smith)
:copyright: semuadmin © 2025
:license: BSD 3-Clause
"""

# pylint: disable=fixme

from datetime import datetime, timezone
from logging import getLogger
from typing import Any, Literal, Optional

from pynmeagps import NMEAMessage, llh2ecef
from pyrtcm import (
    GNSS_FREQUENCIES,
    GNSS_MSM_MAP,
    RTCMMessage,
    carrierphase,
    doppler,
    glo_freq,
    pseudorange,
)
from pyubx2 import UBXMessage

from pygnssutils.globals import VERBOSITY_MEDIUM
from pygnssutils.rinex_globals import (
    _RTCM_ARP,
    _RTCM_NAV,
    _RTCM_NAV_WN,
    _RTCM_OBS,
    COLWIDTH,
    CONT,
    EVENT_TYPE,
    GLO,
    GPS,
    OBS,
    RTCM3,
    UBLOX,
    UBXRINEXGNSS,
)
from pygnssutils.rinex_helpers import (
    DRNX,
    format_antennabsight,
    format_antennadeltahen,
    format_antennadeltaxyz,
    format_antennatype,
    format_antennazerodirazi,
    format_antennazerodirxyz,
    format_approxpos,
    format_centermass,
    format_clockoffset,
    format_cnrunit,
    format_comments,
    format_fileend,
    format_glonassfrq,
    format_glonassphasebias,
    format_headerend,
    format_interval,
    format_leapseconds,
    format_marker,
    format_numsats,
    format_observation_epoch,
    format_observer,
    format_obstypes,
    format_rcvrtype,
    format_sys_antennaphasecentre,
    format_sys_dcbsapplied,
    format_sys_pcvsapplied,
    format_sys_phaseshift,
    format_sys_scalefactor,
    format_timefirstlast,
    get_epoch,
    get_epoch_rtcm,
    get_lli_rtcm,
    get_lli_ubx,
    get_locktime_rtcm,
    get_obscode_ubx,
    get_svcode,
)


class RinexConverterObservation:
    """
    Rinex Observation Converter Class.
    """

    def __init__(
        self,
        app: Any,
        rinex_version: str,
        gnssfilter: tuple[str],
        obsfilter: tuple[str],
        svfilter: tuple[str],
        minobs: int,
        datasource: str,
        marker: tuple[str],
        antenna: tuple[str],
        antennahed: tuple[float, ...],
        receiver: tuple[str],
        observer: str = "",
        verbosity: Literal[-1, 0, 1, 2, 3] = VERBOSITY_MEDIUM,
        logtofile: str = "",
        numformat: str = "E",
        linewrap: int = 1,
        starttime: datetime | str = "",
        **kwargs,
    ):  # pylint: disable=too-many-arguments, too-many-positional-arguments
        """
        Constructor.

        :param Any app: application from which this class is invoked
        :param str rinex_version: RINEX protocol version (3.05)
        :param tuple[str] gnssfilter: List of GNSS codes to process
            (or blank for ALL) e.g. [GPS,GAL]
        :param tuple[str] obsfilter: List of observation codes to process
            (or blank for ALL) e.g. ["1C","2B"]
        :param tuple[str] svfilter: List of SV to process
            (or blank for ALL) e.g. ["G01","E21"]
        :param str datasource: data source (R)
        :param int minobs: Minimum observations per observation type (10)
        :param tuple[str] marker: marker details (name, number, type)
        :param tuple[str] antenna: antenna details (number, type)
        :param tuple(float | str) antennahed: antenna delta H,E,D
        :param tuple[str] receiver: receiver details (number, type, version)
        :param str observer: observer details
        :param Literal[-1,0,1,2,3] verbosity: log message verbosity -1 = critical, 0 = error,
            1 = warning, 2 = info, 3 = debug (1)
        :param str logtofile: fully qualified path to logfile ("" = no logfile)
        :param str numformat: number format 'e' scientific, 'D' fortran
        :param int linewrap: 1 = wrap lines at 80 chars, 0 = don't wrap
        :param datetime | str starttime: approx start time of RTCM observation data (± 3.5 days)
        :param dict kwargs: user-defined keyword arguments to pass to conversion functions
        """

        self.__app = app  # pylint: disable=unused-private-member
        self.logger = getLogger(__name__)

        self._rinex_version = rinex_version
        self._gnssfilter = gnssfilter
        self._obsfilter = obsfilter
        self._svfilter = svfilter
        self._datasource = "R" if datasource == "" else datasource
        self._minobs = minobs
        self._marker_name = marker[0] if len(marker) > 0 else ""
        self._marker_num = marker[1] if len(marker) > 1 else ""
        self._marker_type = marker[2] if len(marker) > 2 else ""
        self._antenna_num = antenna[0] if len(antenna) > 0 else ""
        self._antenna_type = antenna[1] if len(antenna) > 1 else ""
        while len(antennahed) < 3:  # H,E,D
            antennahed += (0.0,)
        self._ant_deltaheight = float(antennahed[0])
        self._ant_deltaen = [float(antennahed[1]), float(antennahed[2])]
        self._rcvr_num = receiver[0] if len(receiver) > 0 else ""
        self._rcvr_type = receiver[1] if len(receiver) > 1 else ""
        self._rcvr_ver = receiver[2] if len(receiver) > 2 else ""
        self._observer = observer
        self.verbosity = int(verbosity)
        self.logtofile = logtofile
        self._numformat = numformat
        self._linewrap = linewrap
        if starttime == "":
            self._starttime = datetime.now(timezone.utc)
        elif isinstance(starttime, str):
            self._starttime = datetime.fromisoformat(starttime)
        else:
            self._startime = starttime
        self._data_cache = {}

        # TODO work out any automated or parameterized derivation of variables below...
        approxpos = kwargs.get("approxpos", "")
        self._approxpos = "" if approxpos == "" else approxpos.split(",")
        self._ant_bsight = ""
        self._ant_deltaxyz = ""
        self._ant_phasecentre = ""
        self._ant_zeroazi = ""
        self._ant_zeroxyz = ""
        self._antphasecentres = {}
        centermass = ""
        self._centermass = "" if centermass == "" else centermass.split(",")
        self._clockoffset = ""
        self._dcbs_applied = {}
        self._glonass_ltfrq = {}
        self._numsats = {}
        self._pcvs_applied = {}
        self._phase_shifts = {}
        self._scale_factors = {}
        self._glonass_pb = {"C1C": 0, "C1P": 0, "C2C": 0, "C2P": 0}
        # TODO work out any automated or parameterized derivation of variables above...
        self._obstypes = {}
        self._obsdata = {}
        self._stored_lli = {}

    def process_input_data(
        self,
        parsed: UBXMessage | RTCMMessage | NMEAMessage,
    ) -> int:
        """
        Process parsed GNSS message(s) containing relevant observation data.

        :param UBXMessage | RTCMMessage | NMEAMessage parsed: parsed message
        :return: number of messages processed
        :rtype: int
        """

        # self.logger.debug(f" Processing OBS input data {parsed.identity=}")
        ret = 0
        if isinstance(parsed, RTCMMessage) and self._datasource.lower() == RTCM3:
            self._datasource = RTCM3
            if parsed.identity in _RTCM_ARP:  # antenna reference point
                self.get_pos_rtcm(parsed)
            if parsed.identity in _RTCM_NAV:  # ephemerides
                self.cache_ephemerides(parsed)
            if parsed.identity in _RTCM_OBS:  # MSM observation
                self.convert_rtcm_msm(parsed)
                ret += 1
        elif isinstance(parsed, UBXMessage) and self._datasource.lower() == UBLOX:
            self._datasource = UBLOX
            if parsed.identity in ("RXM-RAWX", "RXM-RAW"):
                self.convert_ubx_rxmrawx(parsed)
                ret += 1
            if parsed.identity in (
                "NAV-PVT",
                "NAV-POSECEF",
                "NAV-HPPOSECEF",
                "NAV-POSLLH",
                "NAV-HPPOSLLH",
            ):
                self.get_pos_ubx(parsed)
        elif isinstance(parsed, NMEAMessage):
            if parsed.identity[2:] in ("GGA", "GNS"):
                self.get_pos_nmea(parsed)
        return ret

    def process_output_file(self):
        """
        Process RINEX observation file.
        """

        self._format_header()
        self._format_obs_data(self._obsdata)
        self.__app.output(format_fileend(), OBS)

    def _trim_obstypes(self):
        """
        Remove observation types with less than the minimum required
        number of observations.
        """

        for gnssr, obstypes in self._obstypes.items():
            for obstype, numobs in obstypes.items():
                if numobs < self._minobs:
                    self.logger.debug(
                        f"{gnssr} {obstype} omitted - {numobs} < {self._minobs}"
                    )
                    obstypes.pop(obstype)

    def _format_obs_data(self, obsdata: dict[datetime, dict] | str = ""):
        """
        Format observation data for each epoch and prn from obsdata dict.

        Format of obsdata dict::

            obsdata = {
                epoch (datetime) : {
                    "epochflag": epochflag (int),
                    "clkoffset": clkoffset (float),
                    "obs": {
                        gnssr+prn (str): {
                            obscode (str): (obs, lli, ssi),
                            obscode (str): (obs, lli, ssi),
                        },
                        ...,
                    },
                },
                ...,
            }

        :param dict[datetime,dict] | str obsdata: observation data dictionary
        """

        fmt = "f"  # observation records use float format
        if isinstance(obsdata, str):
            obsdata = {}

        for epoch, data in obsdata.items():
            epoch_flag = data.get("epochflag", 0)
            epoch_clkoffset = data.get("clkoffset", 0.0)
            epoch_obs = data.get("obs", {})
            if epoch_obs == {}:
                continue
            if epoch_flag in (0, 1, 6):  # observation or (6) cycle slip
                self.__app.output(
                    format_observation_epoch(
                        epoch, len(epoch_obs), epoch_flag, epoch_clkoffset
                    ),
                    OBS,
                )
                for svcode, observations in sorted(epoch_obs.items()):
                    gnssr = svcode[0:1]
                    prn = svcode[1:3]
                    obs = f"{gnssr}{prn:<2}"  # A1 + I2.2
                    for obscode in self._obstypes[gnssr]:
                        ob, lli, ssi = observations.get(obscode, ("", "", ""))
                        obs += f"{DRNX(ob,14,3,fmt)}{lli:>1}{ssi:>1}"  # F14.3 + I1 + I1
                    if self._linewrap:
                        # first observation line
                        self.__app.output(obs[0:COLWIDTH] + "\n", OBS)
                        obs = obs[COLWIDTH:]
                        # any continuation observation lines
                        while len(obs) > 0:
                            wid = COLWIDTH - len(CONT)
                            self.__app.output(CONT + obs[0:wid] + "\n", OBS)
                            obs = obs[wid:]
                    else:
                        self.__app.output(obs + "\n", OBS)
            elif epoch_flag in (2, 3, 4, 5):  # antenna, site move & external events
                numevents = 0
                self.__app.output(
                    format_observation_epoch("", "", epoch_flag, numevents), OBS
                )  # epoch line
                for i in range(numevents):
                    self.__app.output(
                        format_comments(
                            f"{str(i+1):>3} {EVENT_TYPE[epoch_flag].upper()}"
                        ),
                        OBS,
                    )  # TODO work out automated derivation of event markers?

    def _format_header(self):
        """
        Format observation header lines.
        """

        # redact obstypes with less than the required number of observations
        if self._minobs > 0:
            self._trim_obstypes()

        hdr = (
            self.__app.format_header_common(OBS, self._datasource)
            + format_marker(self._marker_name, self._marker_num, self._marker_type)
            + format_observer(self._observer)
            + format_rcvrtype(self._rcvr_num, self._rcvr_type, self._rcvr_ver)
            + format_antennatype(self._antenna_num, self._antenna_type)
            + format_approxpos(self._approxpos)
            + format_antennadeltahen(self._ant_deltaheight, self._ant_deltaen)
            + format_antennadeltaxyz(self._ant_deltaxyz)
            + format_sys_antennaphasecentre(self._ant_phasecentre)
            + format_antennabsight(self._ant_bsight)
            + format_antennazerodirazi(self._ant_zeroazi)
            + format_antennazerodirxyz(self._ant_zeroxyz)
            + format_centermass(self._centermass)
            + format_obstypes(self._obstypes)
            + format_cnrunit("dbHz")
            + format_interval(self.__app.get_interval(OBS))
            + format_timefirstlast(self.__app.get_start_epoch(OBS), "FIRST")
            + format_timefirstlast(self.__app.get_end_epoch(OBS), "LAST")
            + format_clockoffset(self._clockoffset)
            + format_sys_dcbsapplied(self._dcbs_applied)
            + format_sys_pcvsapplied(self._pcvs_applied)
            + format_sys_scalefactor(self._scale_factors)
            + format_sys_phaseshift(self._phase_shifts)
            + format_glonassfrq(self._glonass_ltfrq)
            + format_glonassphasebias(self._glonass_pb)
            + format_leapseconds(
                self.__app.get_start_epoch(OBS),  # TODO check this is correct date
                self._gnssfilter,
            )
            + format_numsats(len(self._numsats))
            + format_headerend()
        )
        self.__app.output(hdr, OBS)

    def get_pos_ubx(self, data: UBXMessage):
        """
        Get approx marker position from UBX navigation message.

        :param UBXMessage data: parsed UBX message
        """

        try:
            if (
                hasattr(data, "ecefX")
                and hasattr(data, "ecefY")
                and hasattr(data, "ecefZ")
            ):
                # e.g. UBX NAV-POSECEF
                x, y, z = data.ecefX, data.ecefY, data.ecefZ
            else:
                # e.g. UBX NAV-PVT
                lat = data.lat
                lon = data.lon
                hae = 0
                if hasattr(data, "hae"):
                    hae = data.hae
                elif hasattr(data, "height"):
                    hae = data.height
                if lat == "" or lon == "" or hae == "" or (lat == 0 and lon == 0):
                    return
                x, y, z = llh2ecef(lat, lon, hae)
            self._approxpos = [x, y, z]
        except (AttributeError, TypeError) as err:
            raise (err) from err
            # print(f"something went wrong {err}")

    def get_pos_nmea(self, data: NMEAMessage):
        """
        Get approx marker position from NMEA navigation message.

        :param NMEAMessage data: parsed NMEA message
        """

        try:
            lat = data.lat
            lon = data.lon
            alt = data.alt  # hMSL
            sep = data.sep
            if (
                lat == ""
                or lon == ""
                or alt == ""
                or sep == ""
                or (lat == 0 and lon == 0)
            ):
                return
            x, y, z = llh2ecef(lat, lon, alt + sep)
            self._approxpos = [x, y, z]
        except (AttributeError, TypeError) as err:
            raise (err) from err

    def get_pos_rtcm(self, data: RTCMMessage):
        """
        Get approx marker position from RTCM ARP message.

        :param RTCMMessage data: parsed RTCM message
        """

        try:
            self._approxpos = [data.DF025, data.DF026, data.DF027]
        except (AttributeError, TypeError) as err:
            raise (err) from err

    def cache_ephemerides(self, data: RTCMMessage):
        """
        Cache data from RTCM ephemerides messages
        to fill in for data not available in MSM messages.
        This includes:
        - week number (WN) for epoch derivation
        - GLONASS frequency channel k for carrier phase calc
        - GLONASS day and time of week dow, tk

        :param RTCMMessage data. RTCM ephemerides message
        """

        gn, prnf, wnf = _RTCM_NAV_WN[data.identity]
        prn = int(getattr(data, prnf))
        sv = f"{gn}{prn:02d}"
        self._data_cache[sv] = self._data_cache.get(sv, {})
        if data.identity == "1019":  # GPS
            self._data_cache["WN"] = data.DF076
        if data.identity == "1020":  # GLONASS
            self._data_cache[sv]["DF040"] = data.DF040

    def convert_rtcm_msm(self, data: RTCMMessage):
        """
        Extract relevant information from individual RTCM MSM message
        and add to obsdata dictionary, which will be used in the
        _format_observations function to populate the RINEX observation
        output file.

        :param RTCMMessage data: parsed RTCM MSM message
        """

        def ga(att: str, i: int):
            return getattr(data, f"{att}_{i+1:02d}")

        _, gnssr, towf = GNSS_MSM_MAP.get(data.identity[0:3], ("", None, ""))
        if gnssr is None:  # not an MSM message
            return

        msmtype = int(data.identity[3:4])

        # derive epoch from reference date and time of week
        newepoch = False
        tow = int(getattr(data, towf))  # ms
        # DF416 (day of week, upper 3 bits) + DF034 (ms of day, lower 27 bits)
        if gnssr == GLO:
            tow = (data.DF416 << 27) + tow
        epoch = get_epoch_rtcm(gnssr, self._starttime, tow).replace(tzinfo=timezone.utc)

        # initialise observation data dictionary for this epoch
        self._obsdata[epoch] = self._obsdata.get(epoch, {})
        if epoch != self.__app.get_current_epoch(OBS):
            newepoch = True
            self._obsdata[epoch]["epochflag"] = 0
            self._obsdata[epoch]["clkoffset"] = 0.0
            self._obsdata[epoch]["obs"] = {}
        obs = self._obsdata[epoch]["obs"]

        got_doppler = True
        got_phase = True
        sats = {}
        # get rough ranges for each satellite from NSat group
        for i in range(data.NSat):
            prn = int(ga("PRN", i))
            svcode = f"{gnssr}{prn:02d}"
            sats[svcode] = {
                "DF397": ga("DF397", i),
                "DF398": ga("DF398", i),
            }
            # phase range rate (and hence doppler) only available with MSM 5/7
            if msmtype in (5, 7):
                sats[svcode].update({"DF399": ga("DF399", i)})
                if gnssr == GLO:
                    sats[svcode].update({"DF419": ga("DF419", i)})
            else:
                got_doppler = False

        # get fine ranges for each satellite/signal from NCell group
        for i in range(data.NCell):
            prn = int(ga("CELLPRN", i))
            svcode = f"{gnssr}{prn:02d}"
            obscode = ga("CELLSIG", i)

            if self._obstypes.get(gnssr, None) is None:
                self._obstypes[gnssr] = {}

            # get signal frequency from lookup table
            freq = GNSS_FREQUENCIES[(gnssr, int(obscode[0:1]))]
            glo_k = None
            if gnssr == GLO:  # GLONASS needs frequency channel adjustment
                if msmtype in (5, 7):
                    glo_k = sats[svcode]["DF419"]
                else:
                    glo_k = self._data_cache.get(svcode, {}).get("DF040")
                if glo_k is None:
                    got_phase = False
                else:
                    freq = glo_freq(freq, int(obscode[0:1]), glo_k)
            # different MSM use different DF field names
            rpf = "DF405" if msmtype in (6, 7) else "DF400"
            cpf = "DF406" if msmtype in (6, 7) else "DF401"
            llif = "DF407" if msmtype in (6, 7) else "DF402"
            cno = "DF408" if msmtype in (6, 7) else "DF403"
            pr = pseudorange(sats[svcode]["DF397"], sats[svcode]["DF398"], ga(rpf, i))
            # if available data supports carrier phase observations
            if got_phase:
                cp = carrierphase(
                    sats[svcode]["DF397"],
                    sats[svcode]["DF398"],
                    ga(cpf, i),
                    freq,
                )
                locktime, coeff = get_locktime_rtcm(llif, ga(llif, i))
                hci = ga("DF420", i)
                lli = get_lli_rtcm(
                    llif,
                    self._stored_lli.get((svcode, obscode), (None, None, None)),
                    (epoch, locktime, coeff),
                ) + (hci << 1)
                if newepoch:
                    self._stored_lli[(svcode, obscode)] = (epoch, locktime, coeff)
            else:
                cp = ""
                lli = ""
            # if available data supports doppler observations
            if got_doppler:
                do = doppler(sats[svcode]["DF399"], ga("DF404", i), freq)
            else:
                do = ""
            cno = ga(cno, i)

            # filter out any unwanted gnss, signal or satellite codes
            if (
                (self._gnssfilter != ("",) and gnssr not in self._gnssfilter)
                or (self._obsfilter != ("",) and obscode not in self._obsfilter)
                or (self._svfilter != ("",) and svcode not in self._svfilter)
            ):
                continue

            obs[svcode] = obs.get(svcode, {})

            if gnssr == GLO and glo_k is not None:  # GLONASS only
                self._glonass_ltfrq[svcode] = glo_k - 7

            obs[svcode][f"C{obscode}"] = (pr, "", "")
            self._obstypes[gnssr][f"C{obscode}"] = (
                self._obstypes[gnssr].get(f"C{obscode}", 0) + 1
            )
            if got_phase:
                obs[svcode][f"L{obscode}"] = (cp, lli, "")
                self._obstypes[gnssr][f"L{obscode}"] = (
                    self._obstypes[gnssr].get(f"L{obscode}", 0) + 1
                )
            if got_doppler:
                obs[svcode][f"D{obscode}"] = (do, "", "")
                self._obstypes[gnssr][f"D{obscode}"] = (
                    self._obstypes[gnssr].get(f"D{obscode}", 0) + 1
                )
            obs[svcode][f"S{obscode}"] = (cno, "", "")
            self._obstypes[gnssr][f"S{obscode}"] = (
                self._obstypes[gnssr].get(f"S{obscode}", 0) + 1
            )

            self._numsats[svcode] = self._numsats.get(svcode, 0) + 1

        if newepoch and obs != {}:
            self.__app.set_current_epoch(epoch, OBS)

    def convert_ubx_rxmrawx(self, data: UBXMessage):
        """
        Extract relevant information from individual GNSS message
        and add to obsdata dictionary, which will be used in the
        _format_observations function to populate the RINEX observation
        output file.

        :param UBXMessage data: parsed UBX RXM-RAWX message
        """

        def ga(att: str, i: int):
            return getattr(data, f"{att}_{i+1:02d}")

        # derive epoch from week number and time of week
        newepoch = False
        epoch, _ = get_epoch(data.week, data.rcvTow, GPS)

        # initialise observation data dictionary for this epoch
        self._obsdata[epoch] = self._obsdata.get(epoch, {})
        if epoch != self.__app.get_current_epoch(OBS):
            newepoch = True
            self._obsdata[epoch] = {}
            self._obsdata[epoch]["epochflag"] = 0
            self._obsdata[epoch]["clkoffset"] = 0.0
            self._obsdata[epoch]["obs"] = {}

        obs = self._obsdata[epoch]["obs"]
        for i in range(data.numMeas):
            gnss = ga("gnssId", i)
            gnssr = UBXRINEXGNSS[gnss]
            if self._obstypes.get(gnssr, None) is None:
                self._obstypes[gnssr] = {}
            sigid = ga("sigId", i)
            svid = ga("svId", i)
            pr = ga("prMes", i)
            cp = ga("cpMes", i)
            do = ga("doMes", i)
            cno = ga("cno", i)
            svcode = get_svcode(gnssr, svid)
            obscode = get_obscode_ubx(gnss, sigid)

            # filter out any unwanted gnss, signal or satellite codes
            if (
                (self._gnssfilter != ("",) and gnssr not in self._gnssfilter)
                or (self._obsfilter != ("",) and obscode not in self._obsfilter)
                or (self._svfilter != ("",) and svcode not in self._svfilter)
            ):
                continue

            obs[svcode] = obs.get(svcode, {})
            # ssi = get_ssi(cno) # deprecated in 3.05
            lli = 0
            glo_k = None
            if data.identity == "RXM-RAW":
                lli = ga("lli", i)
            elif data.identity == "RXM-RAWX":
                glo_k = ga("freqId", i)
                locktime = ga("locktime", i)
                hci = 0  # int(not ga("halfCyc", i))  # TODO verify this
                lli = get_lli_ubx(
                    self._stored_lli.get((svcode, obscode), (None, None)),
                    (epoch, locktime),
                ) + (hci << 1)
                self._stored_lli[(svcode, obscode)] = epoch, locktime

            if gnssr == GLO and glo_k is not None:  # GLONASS only
                self._glonass_ltfrq[svcode] = glo_k - 7

            obs[svcode][f"C{obscode}"] = (pr, "", "")
            self._obstypes[gnssr][f"C{obscode}"] = (
                self._obstypes[gnssr].get(f"C{obscode}", 0) + 1
            )
            obs[svcode][f"L{obscode}"] = (cp, lli, "")
            self._obstypes[gnssr][f"L{obscode}"] = (
                self._obstypes[gnssr].get(f"L{obscode}", 0) + 1
            )
            obs[svcode][f"D{obscode}"] = (do, "", "")
            self._obstypes[gnssr][f"D{obscode}"] = (
                self._obstypes[gnssr].get(f"D{obscode}", 0) + 1
            )
            obs[svcode][f"S{obscode}"] = (cno, "", "")
            self._obstypes[gnssr][f"S{obscode}"] = (
                self._obstypes[gnssr].get(f"S{obscode}", 0) + 1
            )

            self._numsats[svcode] = self._numsats.get(svcode, 0) + 1

        if newepoch and obs != {}:
            self.__app.set_current_epoch(epoch, OBS)
