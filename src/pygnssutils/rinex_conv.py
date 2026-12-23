"""
rinex_conv.py

RINEX Conversion Common class.

A RINEX conversion utility for observation, navigation and
meteorological data.

Created on 6 Oct 2025

Let the record state that this was coded from scratch by semuadmin
without using LLMs to port an existing library (e.g. RTKLIB).

:author: semuadmin (Steve Smith)
:copyright: semuadmin © 2025
:license: BSD 3-Clause
"""

# pylint: disable=too-many-public-methods, unused-argument, too-many-positional-arguments, too-many-arguments

from datetime import datetime, timezone
from io import BufferedReader
from logging import getLogger
from pathlib import Path
from threading import Event
from typing import Any, Callable, Literal, Optional

from pygnssutils.exceptions import RINEXProcessingError
from pygnssutils.gnssreader import GNSSReader
from pygnssutils.rinex_conv_met import RinexConverterMeteorology
from pygnssutils.rinex_conv_nav import RinexConverterNavigation
from pygnssutils.rinex_conv_obs import RinexConverterObservation
from pygnssutils.rinex_globals import (
    EPOCHMAX,
    EPOCHMIN,
    MET,
    NAV,
    NMEA,
    OBS,
    RINEX4,
    RINEX_CANCELLED,
    RINEX_ERROR,
    RINEX_NORECS,
    RINEX_OK,
    RINEXDATASOURCE,
    RINEXVER_DEFAULT,
    UBLOX,
    UNKNOWN,
)
from pygnssutils.rinex_helpers import (
    format_comments,
    format_doi,
    format_filename,
    format_licenseofuse,
    format_runby,
    format_stationinfo,
    format_version,
    set_filters,
)

RINEXHANDLERS = {
    OBS: RinexConverterObservation,
    NAV: RinexConverterNavigation,
    MET: RinexConverterMeteorology,
}

CUR = "cur"
FILENAME = "fnm"
FRQ = "frq"
HANDLER = "hnd"
PROC = "prc"
MAX = "max"
MIN = "min"
STREAM = "stm"
VERBOSITY_MEDIUM = 1


class RinexConverter:
    """
    Rinex Common Convertor Class.
    """

    def __init__(
        self,
        app,
        rinex_version: str,
        rinex_types: tuple[str],
        gnssfilter: tuple[str],
        obsfilter: tuple[str],
        timecorr: bool,
        ionocorr: bool,
        eopcorr: bool,
        starttime: datetime | str,
        minobs: int,
        marker: tuple[str],
        antenna: tuple[str],
        antennahed: tuple[float | str],
        receiver: tuple[str],
        observer: str,
        comments: tuple[str],
        obssource: str = UBLOX,
        navsource: str = UBLOX,
        metsource: str = NMEA,
        svfilter: tuple[str] = ("",),
        verbosity: Literal[-1, 0, 1, 2, 3] = VERBOSITY_MEDIUM,
        logtofile: str = "",
        numformat: str = "e",  # e scientific, D fortran
        linewrap: int = 1,
        **kwargs,
    ):
        """
        Constructor.

        :param object app: application from which this class is invoked (None)
        :param str rinex_version: RINEX protocol version (3.05)
        :param tuple[str] rinex_type: RINEX output type(s) e.g. ("O","N")
        :param tuple[str] gnssfilter: List of GNSS codes to process \
            (or None for all) e.g. (GPS,GAL)
        :param tuple[str] obsfilter: List of observation codes to process \
            (or None for all) e.g. ()"1C","2B")
        :param tuple[str] svfilter: List of SV to process
            (or blank for ALL) e.g. ("G01","E21")
        :param bool timecorr: Include time (clock) corrections
        :param bool ionocorr: Include ionospheric corrections
        :param bool eopcorr: Include earth orientation corrections
        :param datetime | str starttime: approx start time of RTCM observation data (± 3.5 days)
        :param int minobs: Minimum observations per observation type (0)
        :param tuple[str] marker: marker details (name, number, type)
        :param tuple[str] antenna: antenna details (number, type)
        :param tuple[float | str] antennahed: antenna delta H,E,D
        :param tuple[str] | receiver: receiver details (number, type, version)
        :param str observer: observer details
        :param tuple[str] comments: user comments
        :param str obssource: data source of observation data (u-blox)
        :param str navsource: data source of navigation data (u-blox)
        :param str metsource: data source of meterology data (nmea)
        :param Literal[-1,0,1,2,3] verbosity: log message verbosity -1 = critical, 0 = error, \
            1 = warning, 2 = info, 3 = debug (1)
        :param str logtofile: fully qualified path to logfile ("" = no logfile)
        :param str numformat: number format 'e' scientific, 'D' fortran
        :param dict kwargs: user-defined keyword arguments to pass to conversion functions
        """

        self.logger = getLogger(__name__)
        self.logger.debug(
            (
                f"{rinex_version=}, {rinex_types=}, {gnssfilter=}, {obsfilter=}, {timecorr=}, "
                f"{ionocorr=}, {eopcorr=}, {starttime=}, {minobs=}, {marker=}, {antenna=}, "
                f"{antennahed=}, {receiver=}, {observer=}, {comments=},{obssource=}, "
                f"{navsource=}, {metsource=}, {svfilter=}, {verbosity=}, {logtofile=}"
            )
        )

        # backwards compatibility with pygpsclient <=1.7.0...
        kwargs.pop("datasource", None)

        self.__app = app  # pylint: disable=unused-private-member
        self._rinex_version = RINEXVER_DEFAULT if rinex_version == "" else rinex_version
        self._rinex_types = (OBS, NAV, MET) if rinex_types == ("",) else rinex_types
        self._gnssfilter = gnssfilter
        self._obsfilter = obsfilter
        self._svfilter = svfilter
        self._timecorrflag = timecorr
        self._ionocorrflag = ionocorr
        self._eopcorrflag = eopcorr
        self._obssource = obssource
        self._navsource = navsource
        self._metsource = metsource
        self._starttime = starttime
        self._minobs = minobs
        self._marker = marker
        self._antenna = antenna
        self._antennahed = antennahed
        self._receiver = receiver
        self._observer = observer
        self.user_comments = comments
        self._numformat = numformat.upper()
        self._linewrap = linewrap
        self._tom = UNKNOWN  # cached transmission time of message

        # filter unneeded message protocols/types to speed conversion
        self._protfilter, self._msgfilter = set_filters(
            rinex_types, obssource, navsource, metsource
        )

        self._epochdata = {
            OBS: {MAX: EPOCHMIN, MIN: EPOCHMAX, CUR: EPOCHMIN, FRQ: 0},
            NAV: {MAX: EPOCHMIN, MIN: EPOCHMAX, CUR: EPOCHMIN, FRQ: 0},
            MET: {MAX: EPOCHMIN, MIN: EPOCHMAX, CUR: EPOCHMIN, FRQ: 0},
        }
        self._doi = kwargs.get("doi", "")
        self._license = kwargs.get("license", "")
        self._station = kwargs.get("station", "")
        self.verbosity = int(verbosity)
        self.logtofile = logtofile
        self._logfile = ""

        self._outputs = {}
        self._recs = {}
        self._msgcount = 0
        self._prev_progress = 0

        # set up conversion handlers for OBS, NAV, MET as required
        for rt in self._rinex_types:
            if rt == NAV:
                datasource = self._navsource
            elif rt == MET:
                datasource = self._metsource
            else:  # OBS
                datasource = self._obssource
            self._outputs[rt] = {}
            self._outputs[rt][HANDLER] = RINEXHANDLERS[rt](
                self,
                rinex_version=self._rinex_version,
                gnssfilter=self._gnssfilter,
                obsfilter=self._obsfilter,
                svfilter=self._svfilter,
                timecorr=self._timecorrflag,
                ionocorr=self._ionocorrflag,
                eopcorr=self._eopcorrflag,
                datasource=datasource,
                minobs=self._minobs,
                marker=self._marker,
                antenna=self._antenna,
                antennahed=self._antennahed,
                receiver=self._receiver,
                observer=self._observer,
                numformat=self._numformat,
                linewrap=self._linewrap,
                starttime=self._starttime,
                **kwargs,
            )
            self._outputs[rt][PROC] = 0

    def process_input(
        self,
        infile: Path | str,
        stopevent: Optional[Event] = None,
        progcallback: Optional[Callable] = None,
        **kwargs,
    ) -> int:
        """
        Process binary input file containing UBX, RTCM or NMEA GNSS messages.

        :param Path | str infile: input binary file path
        :param Event | NoneType stopevent: stop event for remote cancellation (None)
        :param Optional[Callable] progcallback: progress update \
            callback function or method (None)
        :return: return code (0 = success, >0 = error)
        :rtype: int
        """

        if isinstance(infile, str):
            infile = Path(infile)

        self._logfile = infile
        outputpath = infile.parent

        # check total number of raw messages in file
        self._msgcount = 0
        with open(infile, "rb") as inputstream:
            gnr = GNSSReader(
                inputstream,
                parsing=False,
                protfilter=self._protfilter,
            )
            for raw, _ in gnr:
                if raw is not None:
                    self._msgcount += 1
        if self._msgcount == 0:
            return RINEX_NORECS

        with open(infile, "rb") as inputstream:
            res = self.process_input_data(
                self._rinex_types,
                inputstream,
                outputpath,
                stopevent,
                progcallback,
                **kwargs,
            )
        return res

    def process_input_data(
        self,
        rinextypes: tuple[str],
        instream: BufferedReader,
        outputpath: Path,
        stopevent: Optional[Event] = None,
        progcallback: Optional[Callable] = None,
        **kwargs,
    ) -> int:
        """
        Process binary data stream.

        :param tuple[str] rinextypes: RINEX conversion type (O, N, M)
        :param BufferedReader instream: input binary file stream
        :param TextIOWrapper outstream: output text file stream
        :param Event | NoneType stopevent: stop event for remote cancellation (None)
        :param Optional[Callable] progcallback: progress update callback \
            function or method (None)
        :return: return code (0 = success, >0 = error)
        :rtype: int
        """
        # pylint: disable=consider-using-with

        res = RINEX_ERROR

        try:
            i = 0
            # parse incoming data stream until complete or cancelled
            gnr = GNSSReader(
                instream,
                parsing=True,
                protfilter=self._protfilter,
                msgfilter=self._msgfilter,
                labelmsm=1,  # RINEX signal format e.g. '1C'
            )
            for raw, parsed in gnr:
                if stopevent is not None:
                    if stopevent.is_set():
                        raise KeyboardInterrupt("Terminated by user")
                if raw is not None:
                    i += 1
                    progress = int(round(97 * i / self._msgcount, 0))
                    self._do_progress_update(progcallback, progress)
                    if parsed is not None:
                        self._recs[parsed.identity] = (
                            self._recs.get(parsed.identity, 0) + 1
                        )
                        for rt in rinextypes:
                            rc = self._outputs[rt][HANDLER].process_input_data(parsed)
                            self._outputs[rt][PROC] += rc

            # setup output file streams for OBS, NAV, MET as required
            for rt in rinextypes:
                if rt == NAV:
                    datasource = self._navsource
                elif rt == MET:
                    datasource = self._metsource
                else:  # OBS
                    datasource = self._obssource
                fnm = format_filename(
                    rt,
                    self._gnssfilter,
                    self._epochdata[rt]["min"],
                    self._epochdata[rt]["max"],
                    self._epochdata[rt]["frq"],
                    outputpath,
                    datasource,
                )
                self._outputs[rt][FILENAME] = fnm
                self._outputs[rt][STREAM] = open(fnm, "w", encoding="utf-8")

            # process accumulated data
            self.process_output_data(rinextypes)
            self._do_progress_update(progcallback, 100)
            res = RINEX_OK

        except (
            AttributeError,
            IndexError,
            KeyError,
            RINEXProcessingError,
            TypeError,
            ValueError,
        ):
            self.logger.exception("RINEX NAV Conversion error")
            res = RINEX_ERROR
        except KeyboardInterrupt:
            self.logger.warning("Terminated by user")
            res = RINEX_CANCELLED

        finally:
            for rt in rinextypes:
                op = self._outputs.get(rt, None)
                if op is not None:
                    if op.get(STREAM, None) is not None:
                        op[STREAM].close()

        return res

    def process_output_data(self, rinextypes: tuple[str]):
        """
        Process any accumulated data for each RINEX category
        (OBS, NAV, MET).

        :param tuple[str] rinextypes: rinex type(s)
        """

        for rt in rinextypes:
            op = self._outputs[rt]
            if op[PROC] > 0:  # only process if at least 1 valid observation
                op[HANDLER].process_output_file()

    def format_header_common(
        self, rinextype: Literal["O", "N", "M"], datasource: str = "R"
    ) -> str:
        """
        Format common header lines.

        :param Literal["O","N","M"] rinextype: rinextype
        :param str datasource: datasource
        :return: formatted string
        :rtype: str
        """

        hdr = (
            format_version(self._rinex_version, rinextype, self._gnssfilter)
            + format_runby()
            + format_comments(f"log: {self._logfile}")
            + format_comments(f"format: {RINEXDATASOURCE.get(datasource, datasource)}")
        )
        if self._gnssfilter != ("",):
            fil = ",".join(self._gnssfilter)
            hdr += format_comments(f"gnss filter: {fil}")
        if self._obsfilter != ("",):
            fil = ",".join(self._obsfilter)
            hdr += format_comments(f"obs filter: {fil}")
        if self._svfilter != ("",):
            fil = ",".join(self._svfilter)
            hdr += format_comments(f"sv filter: {fil}")
        hdr += format_comments(self.user_comments)
        if self._rinex_version >= RINEX4:
            hdr += (
                format_doi(self._doi)
                + format_licenseofuse(self._license)
                + format_stationinfo(self._station)
            )
        return hdr

    def output(self, data: Optional[str | Any], rinextype: Literal["O", "N", "M"]):
        """
        Write formatted data to designated RINEX output file.

        :param Optional[str | Any] data: RINEX formatted string
        :param Literal["O", "N", "M"] rinextype: rinex output type
        """

        if data is None or data == "":
            return

        self._outputs[rinextype][STREAM].write(str(data))
        self._outputs[rinextype][STREAM].flush()

    def _do_progress_update(self, progcallback: Optional[Callable], progress: int):
        """
        Invoke callback function or method to report % complete.

        :param Optional[Callable] progcallback: callback
        :param int progress: % complete
        """

        try:
            if isinstance(progcallback, (Callable)):
                if progress > self._prev_progress:
                    progcallback(progress)
                    self._prev_progress = progress
        except TypeError:
            pass

    def get_current_epoch(self, rt: str) -> datetime:
        """
        Getter for current epoch.

        :return: current epoch
        :rtype: datetime
        """

        return self._epochdata[rt][CUR]

    def set_current_epoch(self, epoch: datetime, rt: str):
        """
        Setter for current epoch.

        Sets observation frequency (interval) and first and last observation epochs.

        :param datetime epoch: current epoch
        :param str rt: rinex type
        """

        if epoch == self._epochdata[rt][CUR]:
            return

        self._epochdata[rt][FRQ] = (epoch - self._epochdata[rt][CUR]).total_seconds()
        self._epochdata[rt][CUR] = epoch
        self._epochdata[rt][MIN] = min(self._epochdata[rt][MIN], epoch)
        self._epochdata[rt][MAX] = max(self._epochdata[rt][MAX], epoch)

    def get_start_epoch(self, rt: str) -> datetime:
        """
        Getter for start epoch (first observation).

        :return: start epoch
        :rtype: datetime
        """

        return self._epochdata[rt][MIN]

    def get_end_epoch(self, rt: str) -> datetime:
        """
        Getter for end epoch (last observation).

        :return: end epoch
        :rtype: datetime
        """

        return self._epochdata[rt][MAX]

    def get_interval(self, rt: str) -> int | float:
        """
        Getter for observation interval (frequency).

        :return: observation interval in seconds
        :rtype: int | float
        """

        return self._epochdata[rt][FRQ]

    @property
    def outputs(self) -> dict[str, tuple[Path, int]]:
        """
        Getter for conversion outputs. For each rinex type:
        (filename, number of records processed)

        :return: outputs
        :rtype: dict[str, tuple[Path, int]]
        """

        outputs = {}
        for rt, values in self._outputs.items():
            outputs[rt] = (values[FILENAME], values[PROC])
        return outputs

    @property
    def tom(self) -> Optional[int]:
        """
        Getter for cached Transmission Time of Message.
        """

        return self._tom

    @tom.setter
    def tom(self, tom: int):
        """
        Setter for cached Transmission Time of Message
        (seconds of week).

        :param int tom: time of transmission (seconds of week)
        :raises: ValueError
        """

        if not 0 <= tom <= 60480:
            ValueError(f"tom must be between 0 and 60480; got {tom}")
        self._tom = tom
