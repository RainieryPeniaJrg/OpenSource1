/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Npgsql;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Integration;

[Collection(Parte3Collection.Name)]
public sealed class IntegrationSchemaTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task MigracionAditiva_CreaTablasSinFkALibros_YRepetirConservaDatos()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        var tables = new[] { "IntegrationOutbox", "IntegrationInbox", "VentaIdempotency", "NotificacionesVenta" };
        var found = (await connection.QueryAsync<string>("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name=ANY(@tables)", new { tables })).ToArray();
        Assert.Equal(tables.Order(), found.Order());
        Assert.Equal(0, await connection.ExecuteScalarAsync<int>("""
            SELECT count(*) FROM information_schema.table_constraints
            WHERE table_name=ANY(@tables) AND constraint_type='FOREIGN KEY'
            """, new { tables }));
        await connection.ExecuteAsync("CREATE TABLE integration_sentinel(value text); INSERT INTO integration_sentinel VALUES ('keep')");
        await lab.MigrateAsync();
        Assert.Equal("keep", await connection.ExecuteScalarAsync<string>("SELECT value FROM integration_sentinel"));
    }
}
