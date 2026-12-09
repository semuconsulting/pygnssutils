"""
gnssntripclient.py

NTRIP client class; essentially an HTTP client capable of
retrieving sourcetable and RTCM3 or SPARTN
correction data from an NTRIP server and (optionally) sending
the correction data to a designated writeable output medium
(serial, file, socket, queue).

Can also transmit client position back to NTRIP server at specified
intervals via formatted NMEA GGA sentences.

Calling app, if defined, can implement the following methods:

- set_event() - create <<ntrip_read>> event
- dialog() - return reference to NTRIP config client dialog
- get_coordinates() - return coordinates from receiver

NB: This utility is used by PyGPSClient - do not change footprint of
any public methods without first checking impact on PyGPSClient -
https://github.com/semuconsulting/PyGPSClient.

Created on 03 Jun 2022

:author: semuadmin (Steve Smith)
:copyright: semuadmin © 2022
:license: BSD 3-Clause
"""

# pylint: disable=too-many-lines

from base64 import b64encode
from datetime import datetime, timedelta, timezone
from io import BufferedWriter, TextIOWrapper
from logging import getLogger
from os import getenv
from queue import Queue
from socket import (
    SHUT_RDWR,
    create_connection,
    gaierror,
    gethostbyname,
    socket,
)
from socket import timeout as socktimeout
from ssl import PROTOCOL_TLS_CLIENT, SSLCertVerificationError, SSLContext, SSLError
from threading import Event, Thread
from types import NoneType
from typing import Any, Literal

from certifi import where as findcacerts
from pynmeagps import GET, NMEAMessage, SocketWrapper
from serial import Serial

from pygnssutils._version import __version__ as VERSION
from pygnssutils.exceptions import ParameterError
from pygnssutils.globals import (
    CLIAPP,
    DEFAULT_BUFSIZE,
    ENCODE_CHUNKED,
    ENCODE_COMPRESS,
    ENCODE_DEFLATE,
    ENCODE_GZIP,
    ENCODE_NONE,
    ENV_MQTT_KEY,
    ENV_NTRIP_PASSWORD,
    ENV_NTRIP_USER,
    ERRCOL,
    FIXES,
    HTTPCODES,
    INFOCOL,
    MAXPORT,
    NOGGA,
    NTRIP2,
    NTRIP_EVENT,
    OUTPORT_NTRIP,
    OUTPUT_NONE,
    OUTPUT_PARSED,
    PYGNSSUTILS_CRT,
    PYGNSSUTILS_CRTPATH,
    SPARTN_DEFAULTKEY,
    VERBOSITY_MEDIUM,
)
from pygnssutils.gnssreader import ERR_LOG, RTCM3_PROTOCOL, SPARTN_PROTOCOL, GNSSReader
from pygnssutils.helpers import find_mp_distance, ipprot2int, set_logging

TIMEOUT = 3
GGALIVE = 0
GGAFIXED = 1
DLGTNTRIP = "NTRIP Configuration"
RTCM = "rtcm"
SPARTN = "spartn"
MAX_RETRY = 5
RETRY_INTERVAL = 5
INACTIVITY_TIMEOUT = 10
WAITTIME = 3


class GNSSNTRIPClient:
    """
    NTRIP client class.
    """

    def __init__(
        self,
        app: Any | NoneType = None,
        retries: int = MAX_RETRY,
        retryinterval: int = RETRY_INTERVAL,
        timeout: int = INACTIVITY_TIMEOUT,
        tlscrtpath: str = getenv(PYGNSSUTILS_CRTPATH, PYGNSSUTILS_CRT),
        verbosity: int = VERBOSITY_MEDIUM,
        logtofile: str = "",
    ):
        """
        Constructor.

        :param Any | NoneType app: application from which this class is invoked (None)
        :param int retries: maximum failed connection retries (5)
        :param int retryinterval: retry interval in seconds (10)
        :param int timeout: inactivity timeout in seconds (10)
        :param str tlscrtpath: Path to self-sign TLS certificate ("pygnssutils.crt")
        :param int verbosity: verbosity (1)
        :param str logtofile: fully qualified path to logfile, or "" for none ("")
        """

        self.__app = app  # Reference to calling application class (if applicable)
        # configure logger with name "pygnssutils" in calling module
        self.verbosity = verbosity
        self.logtofile = logtofile
        self._tlscrtpath = tlscrtpath
        self.logger = getLogger(__name__)
        for module in ("pyrtcm", "pyspartn"):
            set_logging(getLogger(module), self.verbosity, self.logtofile)
        self._ntripqueue = Queue()
        # initialise and persist settings to allow any calling app to retrieve them
        self._settings = {}
        self.settings = self._settings

        try:
            self._retries = retries
            self._retryinterval = retryinterval
            self._timeout = timeout
        except (ParameterError, ValueError, TypeError) as err:
            msg = f"Invalid input arguments {err}"
            self._app_update_status(False, (str(err), ERRCOL))
            raise ParameterError(msg + "\nType gnssntripclient -h for help.") from err

        self._connected = False
        self._stopevent = Event()
        self._sleepevent = Event()
        self._last_gga = datetime.fromordinal(1)
        self._retrycount = 0
        self._ntrip_version = NTRIP2
        self._response_headers = {}
        self._response_status = {}
        self._response_body = None
        self._output = None
        self._clioutput = OUTPUT_NONE

    def __enter__(self):
        """
        Context manager enter routine.
        """

        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        """
        Context manager exit routine.

        Terminates threads in an orderly fashion.
        """

        self.stop()

    def run(
        self,
        server: str = "",
        port: int = 2101,
        https: bool = False,
        selfsign: bool = False,
        mountpoint: str = "",
        datatype: Literal["RTCM", "SPARTN"] = "RTCM",
        version: Literal["1.0", "2.0"] = "2.0",
        ntripuser: str = "anon",
        ntrippassword: str = "password",
        ggainterval: int = -1,  # -1 = None
        ggamode: Literal[0, 1] = 0,
        reflat: float = 0.0,
        reflon: float = 0.0,
        refalt: float = 0.0,
        refsep: float = 0.0,
        spartndecode: bool = False,
        spartnkey: str = SPARTN_DEFAULTKEY,
        spartnbasedate: int | datetime = 0,
        ipprot: str = "IPv4",
        flowinfo: int = 0,  # IPv6, redundant
        scopeid: int = 0,  # IPv6, redundant
        output: Any | NoneType = None,
        stopevent: Event = Event(),
        clioutput: int = OUTPUT_NONE,
    ) -> bool:
        """
        Open NTRIP client connection.

        If calling application implements a "get_coordinates" method to
        obtain live coordinates (i.e. from GNSS receiver), the method will
        use these instead of fixed reference coordinates.

        User login credentials can be obtained from environment variables
        PYGPSCLIENT_USER and PYGPSCLIENT_PASSWORD, or passed as kwargs.

        :param str server: NTRIP server URL ("")
        :param int port: NTRIP port (2101)
        :param bool https: Enable HTTPS (TLS) connection? (0)
        :param bool selfsign: Allow self-sign TLS certificate (0)
        :param str mountpoint: NTRIP mountpoint ("", leave blank to get sourcetable)
        :param Literal["RTCM","SPARTN"] datatype: Data type - RTCM or SPARTN ("RTCM")
        :param Literal["1.0","2.0"] version: NTRIP protocol version ("2.0")
        :param str ntripuser: NTRIP authentication user ("anon")
        :param str ntrippassword: NTRIP authentication password ("password")
        :param int ggainterval: GGA sentence transmission interval (-1 = None)
        :param Literal[0,1] ggamode: GGA pos source; 0 = live from receiver, \
            1 = fixed reference (0)
        :param str reflat: reference latitude (0.0)
        :param str reflon: reference longitude (0.0)
        :param str refalt: reference altitude (0.0)
        :param str refsep: reference separation (0.0)
        :param bool spartndecode: decode SPARTN messages (0)
        :param str spartnkey: SPARTN decryption key
        :param str | datetime spartnbasedate: SPARTN decryption basedate (now(utc))
        :param Any output: writeable output medium (serial, file, socket, queue) (None)
        :param Event stopevent: stopevent to terminate `run()` (internal `Event()`)
        :param int clioutput: CLI output format (0)
        :returns: boolean flag 0 = stream terminated, 1 = streaming data
        :rtype: bool
        """

        # pylint: disable=unused-variable

        try:
            self._stopevent = stopevent
            self._last_gga = datetime.fromordinal(1)
            self.settings = {
                "server": server,
                "port": port,
                "https": https,
                "selfsign": selfsign,
                "mountpoint": mountpoint,
                "datatype": datatype,
                "version": version,
                "ntripuser": ntripuser,
                "ntrippassword": ntrippassword,
                "ggainterval": ggainterval,
                "ggamode": ggamode,
                "reflat": reflat,
                "reflon": reflon,
                "refalt": refalt,
                "refsep": refsep,
                "spartndecode": spartndecode,
                "spartnkey": spartnkey,
                "spartnbasedate": spartnbasedate,
                "output": output,
                "stopevent": stopevent,
                "ipprot": ipprot,
                "flowinfo": flowinfo,  # redundant
                "scopeid": scopeid,  # redundant
            }
            self._clioutput = int(clioutput)
            self._output = output
            if self._settings["server"] == "":
                raise ParameterError(f"Invalid server URL {self._settings['server']}")
            if not 1 < self._settings["port"] < MAXPORT:
                raise ParameterError(f"Invalid port {self._settings['port']}")

        except (ParameterError, ValueError, TypeError) as err:
            msg = f"Invalid input arguments - {err}"
            self._app_update_status(False, (str(err), ERRCOL))
            raise ParameterError(msg + "\nType gnssntripclient -h for help.") from err

        self._connected = True
        self._stopevent.clear()
        self._sleepevent.clear()
        Thread(
            target=self._read_thread,
            args=(
                self._settings,
                self._stopevent,
                self._clioutput,
                self._output,
            ),
            daemon=True,
        ).start()
        if self.settings["mountpoint"] != "":
            return True
        return False

    def stop(self):
        """
        Close NTRIP server connection.
        """

        self._stopevent.set()
        self._sleepevent.set()  # cancel any retry sleep interval
        self._connected = False

    def _read_thread(
        self,
        settings: dict,
        stopevent: Event,
        clioutput: int,
        output: Any,
    ):
        """
        Main read thread.

        Opens socket connection to NTRIP caster and streams RTCM
        or SPARTN output.

        :param dict settings: settings as dictionary
        :param Event stopevent: stop event
        :param int clioutput: CLI output format
        :param Any output: output stream for raw data
        """

        self._retrycount = 0
        hostname = settings["server"]
        errc = ""  # critical error message
        sock = None

        while self._retrycount <= self._retries and not stopevent.is_set():

            try:
                sock = self._open_connection(settings)
                if not self._do_request(sock, settings, stopevent, clioutput, output):
                    # bad response or sourcetable, so quit
                    self.stop()
                    break

            # retryable errors...
            except (
                BrokenPipeError,
                ConnectionAbortedError,
                ConnectionRefusedError,
                ConnectionResetError,
                OverflowError,
                gaierror,
                socktimeout,  # subclass of OSError in Python<=3.9
                TimeoutError,
            ) as err:
                errm = str(repr(err))
                if self._retrycount == self._retries:
                    errc = errm  # no more retries so critical error
                else:
                    self._retrycount += 1
                    errm += (
                        f". Retrying in {self._retryinterval * (2**self._retrycount)} secs "
                        f"({self._retrycount}/{self._retries}) ..."
                    )
                    self._app_update_status(True, (errm, ERRCOL))
            # critical errors...
            except (SSLError, SSLCertVerificationError) as err:
                errc = str(err.strerror)
                if "certificate is not valid for 'www." in str(err.strerror):
                    errc += (
                        f" - try using '{hostname[4:]}' rather than "
                        f"'{hostname}' for the NTRIP caster URL"
                    )
                elif "unable to get local issuer certificate" in str(err.strerror):
                    errc += f" - try adding the NTRIP caster URL SSL certificate to {findcacerts()}"
            except OSError:  # socket already closed, ignore
                errc = "socket closed"
            except Exception as err:  # pylint: disable=broad-exception-caught
                errc = str(repr(err))

            if errc != "":  # break connection on critical error
                self.stop()
                self._app_update_status(False, (errc, ERRCOL))
                break

            if not self._stopevent.is_set() and not self._sleepevent.is_set():
                self._sleepevent.wait(self._retryinterval * (2**self._retrycount))

        self._close_connection(sock)
        self.logger.debug("Socket connection closed")

    def _open_connection(self, settings: dict) -> socket:
        """
        Create a IPv4, IPv6 dual-stack socket connection.

        :param dict settings: settings as dictionary
        :return: socket
        :rtype: socket
        :raises: Various socket error types if connection fails
        """

        hostname = settings["server"]
        sock = create_connection(
            (gethostbyname(hostname), int(settings["port"])),
            timeout=self._timeout,
        )
        if int(settings["https"]):
            context = SSLContext(PROTOCOL_TLS_CLIENT)
            context.load_verify_locations(findcacerts())
            if int(settings.get("selfsign", 0)):
                # context.verify_mode = ssl.CERT_NONE
                context.load_verify_locations(self._tlscrtpath)
                context.check_hostname = False
            sock = context.wrap_socket(sock, server_hostname=hostname)
        return sock

    def _close_connection(self, sock: socket | NoneType):
        """
        Close socket connection.

        :param socket | NoneType sock: open socket
        """

        try:
            if sock is not None:
                sock.shutdown(SHUT_RDWR)
                sock.close()
        except (AttributeError, OSError):  # already closed, ignore
            pass

    def _do_request(
        self,
        sock: socket,
        settings: dict,
        stopevent: Event,
        clioutput: int,
        output: Any,
    ) -> int:
        """
        Send HTTP request to NTRIP server and process incoming data.

        :param dict settings: settings as dictionary
        :param Event stopevent: stop event
        :param int clioutput: CLI output format
        :param Any output: output stream for raw data
        :returns rc: return code (0 - stop, 1 - ok)
        :rtype: int
        :raises: Various socket error types if connection fails
        """

        request_headers = self._set_headers(settings)
        self.logger.debug(f"Request headers:\n{request_headers}")
        self._response_body = b""
        response_header = True

        sock.sendall(request_headers.encode())

        while not stopevent.is_set():
            data = sock.recv(DEFAULT_BUFSIZE)
            if len(data) == 0:
                break
            if response_header:
                self._response_body = self._parse_response_header(data)
                response_header = False
            else:
                if self.is_gnssdata:
                    # stream gnss data until disconnection
                    msg = (
                        f"Streaming {settings['datatype']} data from "
                        f"{settings['server']}:{settings['port']}/{settings['mountpoint']} ..."
                    )
                    self._app_update_status(True, (msg, INFOCOL))
                    self._parse_ntrip_data(
                        sock,
                        settings,
                        stopevent,
                        clioutput,
                        output,
                    )
                else:  # sourcetable
                    self._response_body += data

        if not self.responseok:
            msg = (
                f"Connection failed {self._response_status['code']} "
                f"{self._response_status['description']}"
            )
            self._app_update_status(False, (msg, ERRCOL))
            return 0
        if self.is_sourcetable:
            stable = self._parse_sourcetable(self.response_body)
            self._settings["sourcetable"] = stable
            mp, dist = self._get_closest_mountpoint()
            self._do_output(
                clioutput,
                output,
                self._serialize_sourcetable(stable),
                f"Sourcetable:\n{stable}\nNearest mountpoint: {mp} - {dist} km",
            )
            self._app_update_status(False, ("Sourcetable retrieved", INFOCOL))
            return 0

        return 1

    def _set_headers(self, settings: dict) -> str:
        """
        Construct HTTP(S) GET request headers.

        :param dict settings: settings as dictionary
        :returns: request headers as string
        :rtype: str
        """

        headers = ""
        path = settings["mountpoint"]
        hostname = settings["server"]
        port = settings["port"]
        user = settings["ntripuser"]
        password = settings["ntrippassword"]
        ntrip_version = settings["version"]
        ggainterval = settings["ggainterval"]
        if ggainterval == NOGGA:
            gga = ""
        else:
            gga, _ = self._format_gga()

        cred = b64encode(f"{user}:{password}".encode()).decode()
        headers += f"Authorization: Basic {cred}\r\n"
        httpver = "1.1"
        gga_as_data = ""
        if ntrip_version == NTRIP2:
            headers += "Ntrip-Version: Ntrip/2.0\r\n"
            if ggainterval != NOGGA:
                headers += f"Ntrip-GGA: {gga.decode()}"  # includes \r\n
        else:
            httpver = "1.0"
            if ggainterval != NOGGA:
                gga_as_data = gga.decode()

        return (
            f"GET /{path} HTTP/{httpver}\r\n"
            f"Host: {hostname}:{port}\r\n"
            f"User-Agent: NTRIP pygnssutils/{VERSION}\r\n"
            f"{headers}"
            "Accept: */*\r\n"
            "Connection: close\r\n"
            "\r\n"
            f"{gga_as_data}"
        )

    def _parse_response_header(self, data: bytes) -> bytes:
        """
        Parse response header and body.

        :param bytes data: raw data from socket
        :returns: response body as bytes
        :rtype: bytes
        """

        hdrbdy = data.split(b"\r\n\r\n", 1)
        if len(hdrbdy) == 1:  # no body content
            # some poorly implemented ICY responses only have
            # a single "\r\n" between response header and body
            if hdrbdy[0][:12] == b"ICY 200 OK\r\n":
                hdr, bdy = hdrbdy[0][:10], hdrbdy[0][12:]
            else:
                hdr, bdy = hdrbdy[0], b""
        else:  # has body content
            hdr, bdy = hdrbdy
        # some legacy casters use cp1250 rather than utf-8
        hdr = hdr.decode(errors="backslashreplace").split("\r\n")
        status = hdr[0].split(" ", 3)
        self._response_status = {
            "protocol": status[0],
            "code": int(status[1]),
            "description": HTTPCODES.get(int(status[1]), status[1]),
        }
        for line in hdr:
            rsp = line.split(":", 1)
            if len(rsp) > 1:
                self._response_headers[rsp[0].lower().strip()] = rsp[1].strip()
        self.logger.debug(
            f"Response Headers and Body: {self._response_headers=} {bdy=}"
        )
        return bdy

    def _error_handler(self, err: Exception):
        """
        Error handler.

        :param Exception err: exception
        """

        self.logger.debug(err)

    def _parse_ntrip_data(
        self,
        sock: socket,
        settings: dict,
        stopevent: Event,
        clioutput: int,
        output: Any,
    ):
        """
        Read and parse incoming NTRIP RTCM3/SPARTN data stream.

        :param socket sock: raw socket
        :param dict settings: settings as dictionary
        :param Event stopevent: stop event
        :param int clioutput: CLI output format
        :param Any output: output medium
        :raises: TimeoutError if inactivity timeout exceeded
        """

        parser = None
        raw_data = None
        parsed_data = None
        last_activity = datetime.now()
        stream = SocketWrapper(sock, self.encoding)

        # parser will wrap socket as SocketStream
        if settings["datatype"].lower() == SPARTN:
            protocol = SPARTN_PROTOCOL
        else:
            protocol = RTCM3_PROTOCOL
        parser = GNSSReader(
            stream,
            protfilter=protocol,
            quitonerror=ERR_LOG,
            bufsize=DEFAULT_BUFSIZE,
            labelmsm=1,
            errorhandler=self._error_handler,
            spartnkey=settings.get("spartnkey", "ABCD1234"),
            spartnbasedate=settings.get("spartnbasedate", 0),
        )

        while not stopevent.is_set():
            raw_data, parsed_data = parser.read()
            if raw_data is None:
                if datetime.now() - last_activity > timedelta(seconds=self._timeout):
                    raise TimeoutError(
                        f"Inactivity timeout error after {self._timeout} seconds"
                    )
            else:
                self._do_output(clioutput, output, raw_data, parsed_data)
                last_activity = datetime.now()
            self._send_gga(sock, settings["ggainterval"], clioutput, output)

    def _parse_sourcetable(self, response: str) -> list:
        """
        Parse raw gnss/sourcetable response into list of mountpoints.

        :param str response: response body as string
        :returns: sourcetable as list of mountpoints
        :rtype: list
        """

        self.logger.debug(f"Sourcetable:\n{response=}")
        sourcetable = []
        respons = response.split("\r\n")
        for line in respons:
            if line.find("STR;") >= 0:  # mountpoint entry
                strbits = line.split(";")
                if strbits[0] == "STR":
                    strbits.pop(0)
                    sourcetable.append(strbits)
        return sourcetable

    def _serialize_sourcetable(self, sourcetable: list) -> bytes:
        """
        Serialize sourcetable.

        :param list sourcetable: sourcetable as list
        :returns: sourcetable as bytes
        :rtype: bytes
        """

        srt = ""
        for row in sourcetable:
            for i, col in enumerate(row):
                dlm = "," if i < len(row) - 1 else "\r\n"
                srt += f"{col}{dlm}"
        return bytes(srt, "utf-8")

    def _format_gga(self) -> tuple[bytes | NoneType, NMEAMessage | NoneType]:
        """
        Format NMEA GGA sentence using pynmeagps. The raw string
        output is suitable for sending to an NTRIP socket.
        GGA timestamp will default to current UTC. GGA quality is
        derived from fix string.

        :returns: tuple of (raw NMEA message as bytes, NMEAMessage)
        :rtype: tuple[bytes | NoneType, NMEAMessage | NoneType]
        """

        try:
            lat, lon, alt, sep, fixs, sip, hdop, diffage, diffstation = (
                self._app_get_coordinates()
            )
            lat = float(lat)
            lon = float(lon)
            fixi = FIXES.get(fixs, 1)
            parsed_data = NMEAMessage(
                "GP",
                "GGA",
                GET,
                lat=lat,
                lon=lon,
                quality=fixi,
                numSV=sip,
                HDOP=hdop,
                alt=alt,
                altUnit="M",
                sep=sep,
                sepUnit="M",
                diffAge=diffage,
                diffStation=diffstation,
            )

            return parsed_data.serialize(), parsed_data
        except ValueError:
            return None, None

    def _send_gga(self, sock: socket, ggainterval: int, clioutput: int, output: Any):
        """
        Send NMEA GGA sentence to NTRIP server at prescribed interval.

        :param socket sock: open socket
        :param int ggainterval: GGA send interval in seconds (-1 = don't send)
        :param int clioutput: CLI output format
        :param Any output: writeable output medium e.g. serial port
        """

        if ggainterval != NOGGA:
            if datetime.now() > self._last_gga + timedelta(seconds=ggainterval):
                raw_data, parsed_data = self._format_gga()
                if raw_data is not None and parsed_data is not None:
                    sock.sendall(raw_data)
                    self._do_output(clioutput, output, raw_data, parsed_data)
                self._last_gga = datetime.now()

    def _get_closest_mountpoint(self) -> tuple[str | NoneType, float | NoneType]:
        """
        THREADED
        Find closest mountpoint in sourcetable
        if valid reference lat/lon are available.

        :returns: tuple of (mountpoint, distance)
        :rtype: tuple[str | NoneType, float | NoneType]
        """

        try:
            lat, lon, _, _, _, _, _, _, _ = self._app_get_coordinates()
            closest_mp, dist = find_mp_distance(
                float(lat), float(lon), self._settings["sourcetable"]
            )
            if self._settings["mountpoint"] == "":
                self._settings["mountpoint"] = closest_mp
            self.logger.debug(
                "Closest mountpoint to reference location "
                f"({lat}, {lon}) = {closest_mp}, {dist} km."
            )

        except ValueError:
            return None, None
        return closest_mp, dist

    def _do_output(
        self, clioutput: int, output: Any, raw: bytes | NoneType, parsed: Any | NoneType
    ):
        """
        Send sourcetable/closest mountpoint or RTCM3/SPARTN data to designated output medium.

        If output is Queue, will send both raw and parsed data.

        :param int clioutput: CLI output format
        :param Any output: writeable output medium for raw data
        :param bytes | NoneType raw: raw data
        :param Any | NoneType parsed: parsed message
        """

        if hasattr(parsed, "identity"):
            self.logger.debug(f"Message received: {type(parsed)} {parsed.identity}")

        if output is None:
            if clioutput == OUTPUT_NONE:
                if hasattr(parsed, "identity"):
                    print(parsed.identity)
            elif clioutput == OUTPUT_PARSED:
                print(parsed)

        else:
            # serialize sourcetable if outputting to stream
            if isinstance(raw, list) and not isinstance(output, Queue):
                raw = self._serialize_sourcetable(raw)
            if isinstance(output, (Serial, BufferedWriter)) and raw is not None:
                output.write(raw)
                output.flush()
            elif isinstance(output, TextIOWrapper) and parsed is not None:
                output.write(str(parsed))
                output.flush()
            elif isinstance(output, Queue) and raw is not None:
                output.put(raw if self.__app == CLIAPP else (raw, parsed))
            elif isinstance(output, socket) and raw is not None:
                output.sendall(raw)

        # notify any calling app that data is available
        if self.__app is not None:
            if hasattr(self.__app, "set_event"):
                self.__app.set_event(NTRIP_EVENT)

    def _app_update_status(self, status: bool, msgt: tuple[str, str]):
        """
        Update NTRIP connection status in calling application.

        :param bool status: NTRIP server connection status
        :param tuple[str,str] msgt: (message, color)
        """

        if msgt[1] == ERRCOL:
            self.logger.error(msgt[0])
        else:
            self.logger.debug(msgt[0])
        if self.__app is not None:
            if hasattr(self.__app, "dialog"):
                dlg = self.__app.dialog(DLGTNTRIP)
                if dlg is not None:
                    if hasattr(dlg, "set_controls"):
                        dlg.set_controls(status, msgt)

    def _app_get_coordinates(self) -> tuple:
        """
        Get live coordinates from receiver, or use fixed
        reference position, depending on ggamode setting.

        NB: 'fix' is a string e.g. "3D" or "RTK FLOAT"

        :returns: tuple of coordinate and fix data
        :rtype: tuple
        """

        lat = lon = alt = sep = 0.0
        fix, sip, hdop, diffage, diffstation = ("3D", 15, 0.98, 0, 0)
        if self._settings["ggamode"] == GGAFIXED:  # fixed reference position
            lat = self._settings["reflat"]
            lon = self._settings["reflon"]
            alt = self._settings["refalt"]
            sep = self._settings["refsep"]
        elif self.__app is not None:
            if hasattr(self.__app, "get_coordinates"):  # live position from receiver
                coords = self.__app.get_coordinates()
                if isinstance(coords, tuple):  # old version (PyGPSClient <=1.4.19)
                    _, lat, lon, alt, sep = coords
                else:  # new version uses dict (PyGPSClient >=1.4.20)
                    lat = coords.get("lat", lat)
                    lon = coords.get("lon", lon)
                    alt = coords.get("alt", alt)
                    sep = coords.get("sep", sep)
                    sip = coords.get("sip", sip)
                    fix = coords.get("fix", fix)
                    hdop = coords.get("hdop", hdop)
                    diffage = coords.get("diffage", diffage)
                    diffstation = coords.get("diffstation", diffstation)

        lat, lon, alt, sep = [
            0.0 if c == "" else float(c) for c in (lat, lon, alt, sep)
        ]

        return lat, lon, alt, sep, fix, sip, hdop, diffage, diffstation

    @property
    def settings(self):
        """
        Getter for NTRIP settings.
        """

        return self._settings

    @settings.setter
    def settings(self, kwargs: dict):
        """
        Setter for NTRIP settings.

        :param dict kwargs: NTRIP settings (see run() method for kwargs)
        """

        ipprot = kwargs.get("ipprot", "IPv4")
        self._settings["ipprot"] = ipprot2int(ipprot)
        self._settings["server"] = kwargs.get("server", "")
        self._settings["port"] = int(kwargs.get("port", OUTPORT_NTRIP))
        self._settings["https"] = int(kwargs.get("https", 0))
        self._settings["selfsign"] = int(kwargs.get("selfsign", 0))
        self._settings["flowinfo"] = int(kwargs.get("flowinfo", 0))
        self._settings["scopeid"] = int(kwargs.get("scopeid", 0))
        self._settings["mountpoint"] = kwargs.get("mountpoint", "")
        self._settings["sourcetable"] = kwargs.get("sourcetable", [])
        self._settings["datatype"] = kwargs.get("datatype", RTCM).upper()
        self._settings["version"] = kwargs.get("version", NTRIP2)
        self._ntrip_version = self._settings["version"]
        self._settings["ntripuser"] = kwargs.get(
            "ntripuser", getenv(ENV_NTRIP_USER, "user")
        )
        self._settings["ntrippassword"] = kwargs.get(
            "ntrippassword", getenv(ENV_NTRIP_PASSWORD, "password")
        )
        self._settings["ggainterval"] = int(kwargs.get("ggainterval", NOGGA))
        self._settings["ggamode"] = int(kwargs.get("ggamode", GGALIVE))
        self._settings["reflat"] = kwargs.get("reflat", 0.0)
        self._settings["reflon"] = kwargs.get("reflon", 0.0)
        self._settings["refalt"] = kwargs.get("refalt", 0.0)
        self._settings["refsep"] = kwargs.get("refsep", 0.0)
        self._settings["spartndecode"] = kwargs.get("spartndecode", 0)
        self._settings["spartnkey"] = kwargs.get(
            "spartnkey", getenv(ENV_MQTT_KEY, None)
        )
        self._settings["spartnbasedate"] = kwargs.get(
            "spartbasedate", datetime.now(timezone.utc)
        )

    @property
    def connected(self):
        """
        Connection status getter.
        """

        return self._connected

    @property
    def responseok(self) -> bool:
        """
        Response OK indicator (i.e. 200 OK).

        :returns: True/False
        :rtype: bool
        """

        return self._response_status["code"] == 200

    @property
    def status(self) -> dict:
        """
        Get response status e.g. {protocol: "HTTP/1.1", code: 200, description: "OK"}.

        :returns: dict of protocol, status code, status description
        :rtype: dict
        """

        return self._response_status

    @property
    def content_type(self) -> str:
        """
        Get content type e.g. "text/html" or "gnss/data".

        :returns: content type
        :rtype: str
        """

        return self._response_headers.get("content-type", "")

    @property
    def response_body(self) -> bytes | str | NoneType:
        """
        Get response body if available.

        :returns: response body as bytes or string, depending on encoding
        :rtype: bytes | str | NoneType
        """

        if isinstance(self._response_body, bytes) and (
            "text/" in self.content_type or self.is_sourcetable
        ):
            return self._response_body.decode()
        return self._response_body

    @property
    def encoding(self) -> int:
        """
        Get response transfer-encoding settings
        (chunked, deflate, compress, gzip).

        :returns: OR'd transfer-encoding value
        :rtype: int
        """

        encoding = ENCODE_NONE
        enc = self._response_headers.get("transfer-encoding", "").lower()

        if "chunked" in enc:
            encoding |= ENCODE_CHUNKED
        if "deflate" in enc:  # zlib compression
            encoding |= ENCODE_DEFLATE
        if "compress" in enc:  # Lempel-Ziv-Welch (LZW) compression
            encoding |= ENCODE_COMPRESS
        if "gzip" in enc:  # Lempel-Zif compression with 32-bit CRC
            encoding |= ENCODE_GZIP

        return encoding

    @property
    def is_gnssdata(self) -> bool:
        """
        Check if response is NTRIP data stream (RTCM or SPARTN).

        :returns: gnss/data True/False
        :rtype: bool
        """

        return (
            self.content_type == "gnss/data" or self.status["protocol"].upper() == "ICY"
        )

    @property
    def is_sourcetable(self) -> bool:
        """
        Check if response is NTRIP sourcetable.

        :returns: gnss/sourcetable True/False
        :rtype: bool
        """

        return (
            self.content_type == "gnss/sourcetable"
            or self.status["protocol"].upper() == "SOURCETABLE"
        )

    @property
    def stopevent(self) -> Event:
        """
        Getter for stop event.

        :returns: stop event
        :rtype: Event
        """

        return self._stopevent
