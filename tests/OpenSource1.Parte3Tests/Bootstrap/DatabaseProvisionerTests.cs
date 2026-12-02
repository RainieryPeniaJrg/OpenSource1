/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.Configuration;
using Npgsql;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Bootstrap;

[Collection(Parte3Collection.Name)]
public sealed class DatabaseProvisionerTests(Parte3Fixture fixture)
{
    private IConfiguration Config(string application, string identity) => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = application,
            ["ConnectionStrings:IdentityConnection"] = identity
        }).Build();

    [Fact]
    public async Task Bootstrap_NoAceptaServidorTemporalNiBaseFaltante()
    {
        var provisioner = new DatabaseProvisioner(Config(fixture.AppConnectionString,
            fixture.Connection("missing_" + Guid.NewGuid().ToString("N"))));
        var error = await Assert.ThrowsAsync<PostgresException>(() => provisioner.EnsureAsync(false, CancellationToken.None));
        Assert.Equal("3D000", error.SqlState);
    }

    [Fact]
    public async Task ColdStart_CreaAmbasBasesYRepeticionConservaCentinela()
    {
        var app = "app_" + Guid.NewGuid().ToString("N");
        var identity = "identity_" + Guid.NewGuid().ToString("N");
        var provisioner = new DatabaseProvisioner(Config(fixture.Connection(app), fixture.Connection(identity)));
        await provisioner.EnsureAsync(true, CancellationToken.None);
        await using var admin = new NpgsqlConnection(fixture.AdminConnectionString);
        await admin.OpenAsync();
        await using var count = new NpgsqlCommand("SELECT count(*) FROM pg_database WHERE datname=ANY(@names)", admin);
        count.Parameters.AddWithValue("names", new[] { app, identity });
        Assert.Equal(2L, await count.ExecuteScalarAsync());
        await using var connection = new NpgsqlConnection(fixture.Connection(app));
        await connection.OpenAsync();
        await using (var insert = new NpgsqlCommand("CREATE TABLE sentinel(value text); INSERT INTO sentinel VALUES ('preserve')", connection))
            await insert.ExecuteNonQueryAsync();
        await provisioner.EnsureAsync(true, CancellationToken.None);
        await using var read = new NpgsqlCommand("SELECT value FROM sentinel", connection);
        Assert.Equal("preserve", await read.ExecuteScalarAsync());
    }

    [Fact]
    public async Task BootstrapConcurrente_SerializaMigraciones()
    {
        var config = Config(fixture.AppConnectionString, fixture.IdentityConnectionString);
        var active = 0;
        var maximum = 0;
        async Task<int> Operation(CancellationToken ct)
        {
            var now = Interlocked.Increment(ref active);
            Interlocked.Exchange(ref maximum, Math.Max(maximum, now));
            await Task.Delay(100, ct);
            Interlocked.Decrement(ref active);
            return 1;
        }
        await Task.WhenAll(new DatabaseProvisioner(config).ExclusiveAsync(Operation, CancellationToken.None),
            new DatabaseProvisioner(config).ExclusiveAsync(Operation, CancellationToken.None));
        Assert.Equal(1, maximum);
    }

    [Fact]
    public async Task Cancelacion_NoSeConvierteEnReadinessExitosa()
    {
        using var deadline = new CancellationTokenSource();
        deadline.Cancel();
        var provisioner = new DatabaseProvisioner(Config(fixture.AppConnectionString, fixture.IdentityConnectionString));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => provisioner.EnsureAsync(false, deadline.Token));
    }

    [Fact]
    public async Task SocketUnix_NoSeAceptaComoServidorTcpDefinitivo()
    {
        var socket = new NpgsqlConnectionStringBuilder(fixture.AppConnectionString) { Host = "/tmp" }.ConnectionString;
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new DatabaseProvisioner(Config(socket, socket)).EnsureAsync(false, CancellationToken.None));
    }

    [Fact]
    public async Task SocketEnListaDeHosts_NoSeAceptaAunquePrimerHostSeaTcpValido()
    {
        var app = new NpgsqlConnectionStringBuilder(fixture.AppConnectionString) { Host = "127.0.0.1,/tmp" }.ConnectionString;
        var identity = new NpgsqlConnectionStringBuilder(fixture.IdentityConnectionString) { Host = "127.0.0.1,/tmp" }.ConnectionString;
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new DatabaseProvisioner(Config(app, identity)).EnsureAsync(false, CancellationToken.None));
    }

    [Fact]
    public async Task ServidorTcpTardio_NoAnunciaReadinessAntesDeAutenticar_YSeRecupera()
    {
        await fixture.SetPausedAsync(true);
        Task? attempt = null;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        try
        {
            attempt = new DatabaseProvisioner(Config(fixture.AppConnectionString, fixture.IdentityConnectionString))
                .EnsureAsync(false, deadline.Token);
            // The real connection deadline is three seconds; retain an actual failed handshake before recovery.
            await Task.Delay(TimeSpan.FromSeconds(4), deadline.Token);
            Assert.False(attempt.IsCompleted, "A paused server must not be reported ready or accepted as a terminal success.");
        }
        finally
        {
            await fixture.SetPausedAsync(false);
        }
        await attempt!;
    }
}
