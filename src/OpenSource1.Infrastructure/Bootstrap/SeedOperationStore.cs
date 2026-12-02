/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.Infrastructure.Bootstrap;

public sealed class SeedOperationStore(ApplicationDbContext db)
{
    public Task CompleteAsync(string profile, string operation, CancellationToken ct) =>
        db.Database.ExecuteSqlInterpolatedAsync($"""
            INSERT INTO "BootstrapSeedOperations" ("Profile","Version","OperationId","Status","CompletedAtUtc")
            VALUES ({profile},{SeedManifest.Version},{operation},'complete',now())
            ON CONFLICT ("Profile","Version","OperationId") DO UPDATE
            SET "Status"='complete',"UpdatedAtUtc"=now(),"CompletedAtUtc"=now(),"Detail"=NULL
            """, ct);
}
