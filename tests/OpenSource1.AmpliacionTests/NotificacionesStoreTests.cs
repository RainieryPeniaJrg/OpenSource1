/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data;
using System.Data.Common;
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Dapper;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Npgsql;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.Notificaciones;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class NotificacionesStoreTests(AmpliacionLab lab)
{
    private static readonly CancellationToken Ct=CancellationToken.None;
    private static readonly DateTimeOffset First=new(2026,11,26,3,0,0,TimeSpan.Zero);
    private static NotificacionesLecturaStore Store(IDbSession session,DateTimeOffset? now=null)=>new(session,new FixedClock(now??First));
    private async Task<string> Fresh()
    {
        var db=await lab.NewDatabase(); await using var app=AmpliacionLab.App(db); await app.Database.MigrateAsync(); return db;
    }
    private static async Task<Guid[]> Notices(string db,int count,DateTimeOffset? received=null,DbTransaction? tx=null,DbConnectionHolder? holder=null)
    {
        var ids=Enumerable.Range(1,count).Select(_=>Guid.NewGuid()).ToArray();
        await using var own=new NpgsqlConnection(db); var c=holder?.Connection??own;
        foreach(var id in ids) await c.ExecuteAsync("""
            INSERT INTO "NotificacionesVenta" ("EventId","VentaId","FacturaId","ClienteId","ClienteFacturarAId","Total","Fecha","CreatedAtUtc")
            VALUES (@id,@id,'FV/<legal>&',@id,@id,123.4500,@date,@date)
            """,new {id,date=received??First.AddDays(-1)},tx);
        return ids;
    }
    private sealed record DbConnectionHolder(NpgsqlConnection Connection);
    private static TaskCompletionSource Signal()=>new(TaskCreationOptions.RunContinuationsAsynchronously);
    private static async Task<string> Rows(string db,string table)
    {
        await using var c=new NpgsqlConnection(db);
        return await c.ExecuteScalarAsync<string>($"SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text),'[]'::jsonb)::text FROM \"{table}\" t") ?? throw new InvalidOperationException("Missing row snapshot.");
    }
    [Fact]
    public async Task GlobalSnapshotIncludesHiddenPages()
    {
        var db=await Fresh(); await Notices(db,45);
        var unchanged=await Rows(db,"NotificacionesVenta");
        await using var s=new TestSession(new NpgsqlConnection(db)); var store=Store(s);
        var page=await store.ConsultarAsync("A",new(2,20,true),Ct);
        Assert.Equal(45,page.Total); Assert.Equal(3,page.TotalPaginas); Assert.Equal(20,page.Items.Count);
        Assert.All(page.Items,x=>{Assert.False(x.Leida);Assert.Null(x.LeidaAtUtc);Assert.Equal("DOP",x.Moneda);Assert.Equal("FV/<legal>&",x.FacturaId);Assert.Equal(123.4500m,x.Total);});
        await store.MarcarTodasAsync("A",Ct);
        Assert.Equal(0,(await store.ResumenAsync("A",Ct)).NoLeidas);
        Assert.Equal(45,(await store.ResumenAsync("B",Ct)).NoLeidas);
        await using var c=new NpgsqlConnection(db);
        Assert.Equal(45,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='A'"));
        Assert.Equal(0,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='B'"));
        Assert.Equal(unchanged,await Rows(db,"NotificacionesVenta"));
        var empty=await store.ConsultarAsync("A",new(2,20,true),Ct); Assert.Empty(empty.Items);Assert.Equal(0,empty.Total);Assert.Equal(0,empty.TotalPaginas);
        var far=await store.ConsultarAsync("B",new(int.MaxValue,100),Ct);Assert.Empty(far.Items);Assert.Equal(45,far.Total);
    }
    [Fact]
    public async Task LateCommitRemainsUnread()
    {
        var db=await Fresh(); await Notices(db,2);
        await using var late=new NpgsqlConnection(db);await late.OpenAsync();await using var tx=await late.BeginTransactionAsync(IsolationLevel.ReadCommitted);
        var id=(await Notices(db,1,First.AddYears(-2),tx,new(late)))[0];
        await using var session=new TestSession(new NpgsqlConnection(db));var store=Store(session);
        await store.MarcarTodasAsync("A",Ct); // completes SQL and COMMIT before the held transaction can commit
        await using(var check=new NpgsqlConnection(db)) Assert.Equal(2,await check.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\""));
        await tx.CommitAsync();
        Assert.Equal(1,(await store.ResumenAsync("A",Ct)).NoLeidas);
        var item=Assert.Single((await store.ConsultarAsync("A",new(1,20,true),Ct)).Items);Assert.Equal(id,item.EventId);
        await store.MarcarTodasAsync("A",Ct);Assert.Equal(0,(await store.ResumenAsync("A",Ct)).NoLeidas);
    }
    [Theory]
    [InlineData(false)][InlineData(true)]
    public async Task ConcurrentReadsKeepFirstWinnerAndOtherUser(bool bulkWins)
    {
        var db=await Fresh();var id=(await Notices(db,1))[0];
        var inserted=Signal();var release=Signal();
        await using var observed=new ObservedConnection(new NpgsqlConnection(db));
        observed.AfterNonQuery=async sql=>{if(sql.StartsWith("INSERT",StringComparison.Ordinal)){inserted.TrySetResult();await release.Task.WaitAsync(TimeSpan.FromSeconds(15));}};
        await using var s1=new TestSession(observed);await using var c2=new NpgsqlConnection(db);await c2.OpenAsync();
        var pid=c2.ProcessID;await using var s2=new TestSession(c2);
        var first=Store(s1);var second=Store(s2,First.AddHours(2));
        Task winner=bulkWins?first.MarcarTodasAsync("A",Ct):first.MarcarAsync("A",id,Ct);
        await inserted.Task.WaitAsync(TimeSpan.FromSeconds(15));
        Task loser=bulkWins?second.MarcarAsync("A",id,Ct):second.MarcarTodasAsync("A",Ct);
        try
        {
            // Real PostgreSQL lock barrier, not a scheduling delay or simulated snapshot.
            await using var observer=new NpgsqlConnection(db);var deadline=DateTime.UtcNow.AddSeconds(10);bool blocked=false;
            while(DateTime.UtcNow<deadline)
            {
                blocked=await observer.ExecuteScalarAsync<bool>("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE pid=@pid AND wait_event_type='Lock')",new {pid});
                if(blocked)break;await Task.Yield();
            }
            Assert.True(blocked,"Second database connection must wait on the uncommitted unique-key winner.");Assert.False(loser.IsCompleted);
        }
        finally {release.TrySetResult();}
        await Task.WhenAll(winner,loser).WaitAsync(TimeSpan.FromSeconds(15));
        observed.AfterNonQuery=null;
        await second.MarcarTodasAsync("A",Ct);await second.MarcarAsync("A",id,Ct);
        await using var check=new NpgsqlConnection(db);
        Assert.Equal(1,await check.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\""));
        Assert.Equal(First.UtcDateTime,await check.ExecuteScalarAsync<DateTime>("SELECT \"LeidaAtUtc\" FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='A' AND \"EventId\"=@id",new{id}));
        Assert.Equal(1,(await second.ResumenAsync("B",Ct)).NoLeidas);
    }
    [Fact]
    public async Task FeedSnapshotKeepsItemsFlagsAndTotal()
    {
        var db=await Fresh();var id=(await Notices(db,1))[0];var counted=Signal();var release=Signal();
        await using var observed=new ObservedConnection(new NpgsqlConnection(db));
        observed.AfterScalar=async sql=>{if(sql.Contains("COUNT",StringComparison.OrdinalIgnoreCase)){counted.TrySetResult();await release.Task.WaitAsync(TimeSpan.FromSeconds(15));}};
        await using var s=new TestSession(observed);var store=Store(s);
        var feed=store.ConsultarAsync("A",new(),Ct);
        try
        {
            await counted.Task.WaitAsync(TimeSpan.FromSeconds(15));await Notices(db,1,First.AddDays(1));
            await using var other=new TestSession(new NpgsqlConnection(db));await Store(other).MarcarAsync("A",id,Ct);
        }
        finally {release.TrySetResult();}
        var old=await feed;Assert.Equal(1,old.Total);var item=Assert.Single(old.Items);Assert.Equal(id,item.EventId);Assert.False(item.Leida);Assert.Null(item.LeidaAtUtc);
        observed.AfterScalar=null;var fresh=await store.ConsultarAsync("A",new(),Ct);Assert.Equal(2,fresh.Total);Assert.Equal(2,fresh.Items.Count);
        Assert.True(fresh.Items.Single(x=>x.EventId==id).Leida);Assert.Equal(First,fresh.Items.Single(x=>x.EventId==id).LeidaAtUtc);
    }
    [Fact]
    public async Task Individual404AndCommitFailureNot204()
    {
        var db=await Fresh();await using var s=new TestSession(new NpgsqlConnection(db));var store=Store(s);
        Assert.Equal(LecturaResultado.NoExiste,await store.MarcarAsync("A",Guid.NewGuid(),Ct));
        await store.MarcarTodasAsync("A",Ct);Assert.Equal(0,(await store.ResumenAsync("A",Ct)).NoLeidas);
        var id=(await Notices(db,1))[0];
        Assert.Equal(LecturaResultado.Registrada,await store.MarcarAsync("A",id,Ct));Assert.Equal(LecturaResultado.Registrada,await store.MarcarAsync("A",id,Ct));
        await using var c=new NpgsqlConnection(db);
        await using(var preview=new ApiFactory {Configure=services=>
        {
            services.RemoveAll<INotificacionesLecturas>();services.RemoveAll<IDbSession>();
            services.AddScoped<IDbSession>(_=>new TestSession(new NpgsqlConnection(db)));
            services.AddScoped<INotificacionesLecturas,NotificacionesLecturaStore>();
        }})
        {
            using var previewHttp=preview.Client();using var feed=await previewHttp.GetAsync("/api/notificaciones");Assert.Equal(HttpStatusCode.OK,feed.StatusCode);
            using var json=JsonDocument.Parse(await feed.Content.ReadAsStringAsync());var root=json.RootElement;
            Assert.Equal(1,root.GetProperty("pagina").GetInt32());Assert.Equal(20,root.GetProperty("tamanoPagina").GetInt32());
            Assert.Equal(1,root.GetProperty("total").GetInt64());Assert.Equal(1,root.GetProperty("totalPaginas").GetInt64());
            var notice=Assert.Single(root.GetProperty("items").EnumerateArray());Assert.Equal(id,notice.GetProperty("eventId").GetGuid());
            Assert.Equal("FV/<legal>&",notice.GetProperty("facturaId").GetString());Assert.Equal("DOP",notice.GetProperty("moneda").GetString());
            Assert.Equal(123.4500m,notice.GetProperty("total").GetDecimal());Assert.False(notice.GetProperty("leida").GetBoolean());
            Assert.Equal(JsonValueKind.Null,notice.GetProperty("leidaAtUtc").ValueKind);
            Assert.Equal(First.AddDays(-1),notice.GetProperty("fechaEvento").GetDateTimeOffset());Assert.Equal(First.AddDays(-1),notice.GetProperty("recibidaAtUtc").GetDateTimeOffset());
            Assert.Equal(9,notice.EnumerateObject().Count());Assert.True(feed.Headers.CacheControl?.NoStore);
            using var missing=await previewHttp.PostAsync($"/api/notificaciones/{Guid.NewGuid()}/leida",null);Assert.Equal(HttpStatusCode.NotFound,missing.StatusCode);Assert.True(missing.Headers.CacheControl?.NoStore);
        }
        await c.ExecuteAsync("""
            CREATE FUNCTION t1_fail_commit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'owned_commit_failure'; END $$;
            CREATE CONSTRAINT TRIGGER t1_failure AFTER INSERT ON "NotificacionesVentaLecturas" DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION t1_fail_commit();
            """);
        await Assert.ThrowsAsync<PostgresException>(()=>store.MarcarAsync("B",id,Ct));
        await Assert.ThrowsAsync<PostgresException>(()=>store.MarcarTodasAsync("B",Ct));
        Assert.Equal(0,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='B'"));
        await using var f=new ApiFactory {Configure=services=>
        {
            services.RemoveAll<INotificacionesLecturas>();services.RemoveAll<IDbSession>();
            services.AddScoped<IDbSession>(_=>new TestSession(new NpgsqlConnection(db)));
            services.AddScoped<INotificacionesLecturas,NotificacionesLecturaStore>();
        }};
        using var http=f.Client();
        using var one=await http.PostAsync($"/api/notificaciones/{id}/leida",null);Assert.Equal(HttpStatusCode.InternalServerError,one.StatusCode);
        using var all=await http.PostAsync("/api/notificaciones/leidas",null);Assert.Equal(HttpStatusCode.InternalServerError,all.StatusCode);
        Assert.True(all.Headers.CacheControl?.NoStore);Assert.DoesNotContain("owned_commit_failure",await all.Content.ReadAsStringAsync());
    }
    [Fact]
    public async Task MigrationFreshUpgradePreservesBusinessRows()
    {
        var upgrade=await lab.NewDatabase();await using var old=AmpliacionLab.App(upgrade);
        await old.GetService<IMigrator>().MigrateAsync("20261117034500_Parte3Operaciones");
        var id=(await Notices(upgrade,1))[0];
        await using(var ledger=new NpgsqlConnection(upgrade))
        {
            var register=await ledger.ExecuteScalarAsync<long>("""
                INSERT INTO "RegistrosContables" ("NumeroRegistro","DesdeMovimiento","HastaMovimiento","FechaCreacion","CreadoPor","TipoOrigen","ClaveOrigen")
                VALUES ('T1-OWNED',1,2,@now,'owned',0,'t1') RETURNING "Id"
                """,new {now=First});
            await ledger.ExecuteAsync("""
                INSERT INTO "MovimientosContables" ("CuentaContableId","NumeroCuenta","FechaRegistro","FechaDocumento","TipoDocumento","Descripcion","Importe","Debito","Credito","RegistroContableId","TipoOrigen","ClaveOrigen","CreatedAtUtc","CreatedBy")
                VALUES ('f1000000-0000-0000-0000-000000000002','1101','2026-11-26','2026-11-26',0,'owned',10,10,0,@register,0,'t1',@now,'owned'),
                ('f1000000-0000-0000-0000-000000000008','4101','2026-11-26','2026-11-26',0,'owned',-10,0,10,@register,0,'t1',@now,'owned')
                """,new{register,now=First});
            Assert.Equal(2,await ledger.ExecuteScalarAsync<int>("SELECT count(*) FROM \"MovimientosContables\""));
            Assert.Equal(0m,await ledger.ExecuteScalarAsync<decimal>("SELECT sum(\"Importe\") FROM \"MovimientosContables\""));
        }
        // Representative real business tables, with complete row snapshots of EVERY pre-existing table.
        await using var c=new NpgsqlConnection(upgrade);
        await c.ExecuteAsync("""
            INSERT INTO "IntegrationInbox" ("ConsumerName","EventId","PayloadHash","ProcessedAtUtc") VALUES ('owned',@id,'synthetic',@now);
            """,new{id,now=First});
        var tables=(await c.QueryAsync<string>("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> '__EFMigrationsHistory' ORDER BY tablename")).ToArray();
        var before=new Dictionary<string,string>();foreach(var table in tables)before[table]=await Rows(upgrade,table);
        var identityDb=await lab.NewDatabase();await using var identity=AmpliacionLab.Identity(identityDb);await identity.Database.MigrateAsync();
        identity.Users.Add(new Usuario{Id="owned/string",UserName="synthetic",NormalizedUserName="SYNTHETIC",IsActive=false});await identity.SaveChangesAsync();
        var identityBefore=await Rows(identityDb,"AspNetUsers"); // never logged or persisted outside memory
        await old.Database.MigrateAsync();var fresh=await Fresh();
        foreach(var table in tables)Assert.True(before[table]==await Rows(upgrade,table),"Existing business rows changed: "+table);
        Assert.True(identityBefore==await Rows(identityDb,"AspNetUsers"),"Separate Identity changed.");
        foreach(var db in new[]{upgrade,fresh})
        {
            await using var q=new NpgsqlConnection(db);
            Assert.Equal(0,await q.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\""));
            Assert.Equal(1,await q.ExecuteScalarAsync<int>("SELECT count(*) FROM pg_indexes WHERE tablename='NotificacionesVenta' AND indexdef LIKE '%\"CreatedAtUtc\" DESC, \"EventId\" DESC%'"));
            Assert.Equal(1,await q.ExecuteScalarAsync<int>("SELECT count(*) FROM pg_constraint WHERE conrelid='\"NotificacionesVentaLecturas\"'::regclass AND contype='f' AND confdeltype='r'"));
            await using var model=AmpliacionLab.App(db);Assert.False(model.Database.HasPendingModelChanges());
            var migration=model.GetService<IMigrationsAssembly>().Migrations["20261126030000_NotificacionesLecturas"];
            var target=model.GetService<IMigrationsAssembly>().CreateMigration(migration,"Npgsql.EntityFrameworkCore.PostgreSQL").TargetModel;
            Assert.NotNull(target.FindEntityType(typeof(NotificacionVentaLectura).FullName!));
        }
        await using var session=new TestSession(new NpgsqlConnection(upgrade));await Store(session).MarcarAsync("A",id,Ct);
        var deletion=await Assert.ThrowsAsync<PostgresException>(()=>c.ExecuteAsync("DELETE FROM \"NotificacionesVenta\" WHERE \"EventId\"=@id",new{id}));Assert.Equal("23503",deletion.SqlState);
    }
    [Fact]
    public async Task OrderFlagsFilteredTotalsAndCancellationAreReal()
    {
        var db=await Fresh();var ids=await Notices(db,3);
        await using var s=new TestSession(new NpgsqlConnection(db));var store=Store(s);
        var initial=await store.ConsultarAsync("A",new(1,1),Ct);
        await using var c=new NpgsqlConnection(db);var expected=await c.QueryAsync<Guid>("SELECT \"EventId\" FROM \"NotificacionesVenta\" ORDER BY \"CreatedAtUtc\" DESC,\"EventId\" DESC");
        Assert.Equal(expected.First(),Assert.Single(initial.Items).EventId);Assert.Equal(3,initial.Total);Assert.Equal(3,initial.TotalPaginas);
        await store.MarcarAsync("A",ids[0],Ct);var filtered=await store.ConsultarAsync("A",new(1,100,true),Ct);
        Assert.Equal(2,filtered.Total);Assert.Equal(1,filtered.TotalPaginas);Assert.Equal(2,filtered.Items.Count);Assert.DoesNotContain(filtered.Items,x=>x.EventId==ids[0]);
        using var cancel=new CancellationTokenSource();cancel.Cancel();await Assert.ThrowsAnyAsync<OperationCanceledException>(()=>store.ResumenAsync("A",cancel.Token));
        await using var tx=await s.Connection.BeginTransactionAsync();s.CurrentTransaction=tx;
        await Assert.ThrowsAsync<InvalidOperationException>(()=>store.ConsultarAsync("A",new(),Ct));
        await Assert.ThrowsAsync<InvalidOperationException>(()=>store.MarcarTodasAsync("A",Ct));await tx.RollbackAsync();
    }
}
