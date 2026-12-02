from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.release import context_files

class ReleaseContextTests(unittest.TestCase):
    def test_private_canary_paths_never_in_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            allowed=['src/OpenSource1.Api/Program.cs','src/OpenSource1.Infrastructure/Data/Migrations/new.cs','Dockerfile.api']
            denied=['.local/secret','.superpowers/secret','backups/test.sql','src/OpenSource1.Api/.env.x','src/OpenSource1.Api/logs/secret','src/OpenSource1.Blazor/storage/uploads/x','src/OpenSource1.Blazor/node_modules/x','src/OpenSource1.Api/appsettings.Production.json','src/OpenSource1.Api/old.dump','src/OpenSource1.Api/bin/x','src/OpenSource1.Api/x.tar.gz','docs/capture.png']
            for name in allowed+denied:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('synthetic-canary' if name in denied else 'product')
            actual={str(p.relative_to(root)) for p in context_files(root)}
            self.assertEqual(set(allowed),actual)
    def test_symlink_source_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'src/OpenSource1.Api';p.mkdir(parents=True);(root/'private').write_text('canary');(p/'x.cs').symlink_to(root/'private')
            with self.assertRaises(ValueError):context_files(root)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
