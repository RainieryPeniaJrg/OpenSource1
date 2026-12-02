/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Metadata;
using Microsoft.EntityFrameworkCore.Storage;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.Infrastructure.Bootstrap;

/// <summary>Insert missing model-managed rows in dependency order; never update user edits or counters.</summary>
public sealed class BaseCatalogSeeder(ApplicationDbContext db)
{
    public async Task<SeedStage> RunAsync(CancellationToken ct)
    {
        var types = db.GetService<IDesignTimeModel>().Model.GetEntityTypes().ToArray();
        var visited = new HashSet<IEntityType>();
        var ordered = new List<IEntityType>();
        void Visit(IEntityType type)
        {
            if (!visited.Add(type)) return;
            foreach (var fk in type.GetForeignKeys()) Visit(fk.PrincipalEntityType);
            ordered.Add(type);
        }
        foreach (var type in types) Visit(type);
        var created = 0;
        var existing = 0;
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        foreach (var type in ordered)
        {
            var table = StoreObjectIdentifier.Table(type.GetTableName()!, type.GetSchema());
            foreach (var row in type.GetSeedData(providerValues: true))
            {
                await using var command = db.Database.GetDbConnection().CreateCommand();
                command.Transaction = transaction.GetDbTransaction();
                var fields = row.Where(p => type.FindProperty(p.Key)?.GetColumnName(table) is not null).ToArray();
                var columns = fields.Select(p => Quote(type.FindProperty(p.Key)!.GetColumnName(table)!));
                command.CommandText = $"INSERT INTO {Quote(table.Name)} ({string.Join(',', columns)}) VALUES ({string.Join(',', fields.Select((_, i) => "@p" + i))}) ON CONFLICT DO NOTHING";
                for (var i = 0; i < fields.Length; i++)
                {
                    var parameter = command.CreateParameter();
                    parameter.ParameterName = "p" + i;
                    parameter.Value = fields[i].Value ?? DBNull.Value;
                    command.Parameters.Add(parameter);
                }
                if (await command.ExecuteNonQueryAsync(ct) == 1) created++; else existing++;
            }
        }
        await new SeedOperationStore(db).CompleteAsync("base", "catalogs", ct);
        await transaction.CommitAsync(ct);
        return new("catalogs", created, existing);
    }

    private static string Quote(string value) => '"' + value.Replace("\"", "\"\"") + '"';
}
