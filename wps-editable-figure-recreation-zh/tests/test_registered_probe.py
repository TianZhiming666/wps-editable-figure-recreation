"""Offline checks: probe must use the registered MCP launch environment."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import asyncio,importlib.util,json,os,sys,tempfile,unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('probe_registered',ROOT/'scripts/probe_wps_mcp.py')
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
class StoppedBeforeServer(Exception):pass
class RegisteredProbe(unittest.TestCase):
    def run_until_launch(self,home,source=None):
        seen=[]
        def blocked(params):
            seen.append(params)
            raise StoppedBeforeServer('offline guard')
        args=type('Args',(),{'source_root':source,'draw':False})
        with patch.dict(os.environ,{'CODEX_HOME':str(home)},clear=False),patch.object(probe,'stdio_client',blocked):
            with self.assertRaises(StoppedBeforeServer):asyncio.run(probe.probe(args))
        self.assertEqual(len(seen),1)
        return seen[0]

    def test_uses_registered_python_args_and_pythonpath(self):
        with tempfile.TemporaryDirectory()as td:
            home=Path(td)
            (home/'config.toml').write_text('[mcp_servers.wps_slide_mcp]\ncommand="test-python.exe"\nargs=["-m","wps_slide_mcp.server"]\n[mcp_servers.wps_slide_mcp.env]\nPYTHONPATH="test-source"\n',encoding='utf-8')
            p=self.run_until_launch(home)
            self.assertEqual(p.command,'test-python.exe')
            self.assertEqual(p.args,['-m','wps_slide_mcp.server'])
            self.assertEqual(p.env['PYTHONPATH'],'test-source')

    def test_explicit_source_root_takes_precedence(self):
        with tempfile.TemporaryDirectory()as td:
            home=Path(td);src=home/'checkout/src/wps_slide_mcp';src.mkdir(parents=True);(src/'server.py').write_text('')
            (home/'config.toml').write_text('[mcp_servers.wps_slide_mcp]\ncommand="wrong-for-this-call"\nargs=[]\n')
            p=self.run_until_launch(home,str(home/'checkout'))
            self.assertEqual(p.command,sys.executable)
            self.assertTrue(p.env['PYTHONPATH'].startswith(str(home/'checkout/src')))

    def test_no_config_retains_current_interpreter(self):
        with tempfile.TemporaryDirectory()as td:
            p=self.run_until_launch(Path(td))
            self.assertEqual(p.command,sys.executable)
            self.assertEqual(p.args,['-m','wps_slide_mcp.server'])

if __name__=='__main__':unittest.main()
