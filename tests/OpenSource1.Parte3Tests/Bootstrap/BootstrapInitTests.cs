/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Npgsql;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Bootstrap;

[Collection(Parte3Collection.Name)]
public sealed class BootstrapInitTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task InitPostgres_Repetido_ConservaAmbasBasesYDatos()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root is not null && !File.Exists(Path.Combine(root.FullName, "test.slnx"))) root = root.Parent;
        Assert.NotNull(root);
        var script = await File.ReadAllTextAsync(Path.Combine(root.FullName, "init-postgres.sh"));
        await using var connection = new NpgsqlConnection(fixture.AppConnectionString);
        await connection.OpenAsync();
        await using (var create = new NpgsqlCommand("CREATE TABLE init_sentinel(value text); INSERT INTO init_sentinel VALUES ('keep')", connection))
            await create.ExecuteNonQueryAsync();
        var first = await fixture.RunInitScriptAsync(script);
        Assert.True(first.ExitCode == 0, first.Output);
        var second = await fixture.RunInitScriptAsync(script);
        Assert.True(second.ExitCode == 0, second.Output);
        await using var read = new NpgsqlCommand("SELECT value FROM init_sentinel", connection);
        Assert.Equal("keep", await read.ExecuteScalarAsync());
        await using var identity = new NpgsqlConnection(fixture.IdentityConnectionString);
        await identity.OpenAsync();
        Assert.Equal(System.Data.ConnectionState.Open, identity.State);
    }
}
