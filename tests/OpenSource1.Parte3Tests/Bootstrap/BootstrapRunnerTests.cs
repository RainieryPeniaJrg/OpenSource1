/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Bootstrap;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Bootstrap;

[Collection(Parte3Collection.Name)]
public sealed class BootstrapRunnerTests(Parte3Fixture fixture)
{
    private ServiceProvider Services(string app, string identity)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = fixture.Connection(app),
            ["ConnectionStrings:IdentityConnection"] = fixture.Connection(identity)
        }).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(config);
        services.AddLogging();
        services.AddHttpContextAccessor();
        services.AddApplicationData(config);
        services.AddSingleton<DatabaseProvisioner>();
        services.AddSingleton<BootstrapRunner>();
        return services.BuildServiceProvider();
    }

    [Fact]
    public async Task MigrarDosVeces_AplicaHistorialYJournalSinBorrarDatos()
    {
        var app = "runner_" + Guid.NewGuid().ToString("N");
        var identity = "runnerid_" + Guid.NewGuid().ToString("N");
        await using var services = Services(app, identity);
        var runner = services.GetRequiredService<BootstrapRunner>();
        var first = await runner.RunAsync(new("migrate", "base"), CancellationToken.None);
        Assert.True(first.Success, string.Join(';', first.Stages));
        Assert.Contains(first.Stages, s => s.Stage == "application-migrate" && s.Status == "complete" && s.Version is not null);
        Assert.Contains(first.Stages, s => s.Stage == "identity-migrate" && s.Status == "complete");
        await using var connection = new NpgsqlConnection(fixture.Connection(app));
        await connection.OpenAsync();
        await using (var journal = new NpgsqlCommand("SELECT to_regclass('\"BootstrapSeedOperations\"') IS NOT NULL", connection))
            Assert.Equal(true, await journal.ExecuteScalarAsync());
        await using (var insert = new NpgsqlCommand("CREATE TABLE runner_sentinel(value text); INSERT INTO runner_sentinel VALUES ('keep')", connection))
            await insert.ExecuteNonQueryAsync();
        var second = await runner.RunAsync(new("migrate", "base"), CancellationToken.None);
        Assert.True(second.Success, string.Join(';', second.Stages));
        await using var read = new NpgsqlCommand("SELECT value FROM runner_sentinel", connection);
        Assert.Equal("keep", await read.ExecuteScalarAsync());
    }

    [Fact]
    public async Task SegundaBaseFalla_InformeParcialReanudable()
    {
        var app = "partial_" + Guid.NewGuid().ToString("N");
        var identity = "partialid_" + Guid.NewGuid().ToString("N");
        await using var services = Services(app, identity);
        await services.GetRequiredService<DatabaseProvisioner>().EnsureAsync(true, CancellationToken.None);
        await using var connection = new NpgsqlConnection(fixture.Connection(identity));
        await connection.OpenAsync();
        await using (var corrupt = new NpgsqlCommand("CREATE TABLE \"__EFMigrationsHistory\" (\"MigrationId\" integer PRIMARY KEY, \"ProductVersion\" text NOT NULL); INSERT INTO \"__EFMigrationsHistory\" VALUES (1,'broken')", connection))
            await corrupt.ExecuteNonQueryAsync();
        var runner = services.GetRequiredService<BootstrapRunner>();
        var first = await runner.RunAsync(new("migrate", "base"), CancellationToken.None);
        Assert.False(first.Success);
        Assert.Contains(first.Stages, s => s.Stage == "application-migrate" && s.Status == "complete");
        Assert.Contains(first.Stages, s => s.Stage == "identity-migrate" && s.Status == "failed");
        await using (var repair = new NpgsqlCommand("ALTER TABLE \"__EFMigrationsHistory\" RENAME TO broken_lab_history", connection))
            await repair.ExecuteNonQueryAsync();
        var second = await runner.RunAsync(new("migrate", "base"), CancellationToken.None);
        Assert.True(second.Success, string.Join(';', second.Stages));
    }

    [Fact]
    public async Task Verificar_NoCreaBasesNiAnunciaListoSinSeed()
    {
        var app = "verify_" + Guid.NewGuid().ToString("N");
        var identity = "verifyid_" + Guid.NewGuid().ToString("N");
        await using var services = Services(app, identity);
        var result = await services.GetRequiredService<BootstrapRunner>().RunAsync(new("verify", "base"), CancellationToken.None);
        Assert.False(result.Success);
        await using var connection = new NpgsqlConnection(fixture.AdminConnectionString);
        await connection.OpenAsync();
        await using var count = new NpgsqlCommand("SELECT count(*) FROM pg_database WHERE datname=ANY(@names)", connection);
        count.Parameters.AddWithValue("names", new[] { app, identity });
        Assert.Equal(0L, await count.ExecuteScalarAsync());
    }
}
