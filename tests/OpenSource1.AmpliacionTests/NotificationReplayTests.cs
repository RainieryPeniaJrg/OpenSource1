/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Npgsql;
using OpenSource1.Application.Features.Notificaciones;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

// Real isolated PostgreSQL + production processor/stores. Direct processor calls are
// NOT a Rabbit transport/ACK proof; the deployed journey supplies that separate layer.
[Collection(AmpliacionCollection.Name)]
public sealed class NotificationReplayTests(AmpliacionLab lab)
{
    private static readonly DateTimeOffset First = new(2026,11,26,3,0,0,TimeSpan.Zero);
    private static VentaRealizadaV1 Message() => new(Guid.NewGuid(),1,"VentaRealizada",Guid.NewGuid(),"T6-OWN",Guid.NewGuid(),Guid.NewGuid(),First,new(2026,11,26),118m,"DOP","T6-own-replay");
    private static DbSession Session(string db) => new(new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?> { ["ConnectionStrings:DefaultConnection"]=db }).Build());
    private static async Task<ProcessingOutcome> Process(string db,VentaRealizadaV1 message)
    {
        await using var session=Session(db);
        return await new VentaEventProcessor(session,new InboxStore(session,TimeProvider.System),new NotificacionVentaStore(session,TimeProvider.System)).ProcessAsync(message,CancellationToken.None);
    }
    private async Task<string> Fresh()
    {
        var db=await lab.NewDatabase();await using var app=AmpliacionLab.App(db);await app.Database.MigrateAsync();return db;
    }
    private static async Task Read(string db,Guid id)
    {
        await using var session=new TestSession(new NpgsqlConnection(db));
        Assert.Equal(LecturaResultado.Registrada,await new NotificacionesLecturaStore(session,new FixedClock(First)).MarcarAsync("T6-reader-A",id,CancellationToken.None));
    }
    private static async Task AssertReadUnchanged(string db,Guid id)
    {
        await using var c=new NpgsqlConnection(db);
        Assert.Equal(1,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='T6-reader-A' AND \"EventId\"=@id",new{id}));
        Assert.Equal(First.UtcDateTime,await c.ExecuteScalarAsync<DateTime>("SELECT \"LeidaAtUtc\" FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='T6-reader-A' AND \"EventId\"=@id",new{id}));
        Assert.Equal(1,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\" WHERE \"EventId\"=@id",new{id}));
        Assert.Equal(1,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\" WHERE \"EventId\"=@id",new{id}));
        Assert.Equal(0,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVentaLecturas\" WHERE \"UserId\"='T6-reader-B'"));
    }
    [Fact]
    public async Task RedeliveryWithExistingReadKeepsFirstRead()
    {
        var db=await Fresh();var message=Message();Assert.Equal(ProcessingOutcome.Processed,await Process(db,message));await Read(db,message.EventId);
        for(var i=0;i<3;i++)Assert.Equal(ProcessingOutcome.Duplicate,await Process(db,message));
        await Read(db,message.EventId);await AssertReadUnchanged(db,message.EventId);
    }
    [Fact]
    public async Task CommitBeforeAckRedeliveryKeepsExistingRead()
    {
        var db=await Fresh();var message=Message();Assert.Equal(ProcessingOutcome.Processed,await Process(db,message));await Read(db,message.EventId);
        // Previous processing scope has committed/disposed; emulate loss of transport ACK
        // by calling a fresh scope with the identical event, not by claiming a real ACK cut.
        Assert.Equal(ProcessingOutcome.Duplicate,await Process(db,message));await AssertReadUnchanged(db,message.EventId);
    }
    [Fact]
    public async Task RollbackBeforeCommitPreservesOtherExistingReadAndRedeliveryCompletes()
    {
        var db=await Fresh();var prior=Message();Assert.Equal(ProcessingOutcome.Processed,await Process(db,prior));await Read(db,prior.EventId);
        await using var c=new NpgsqlConnection(db);
        await c.ExecuteAsync("""
            CREATE FUNCTION t6_reject() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 't6_owned_effect_refused'; END $$;
            CREATE TRIGGER t6_reject BEFORE INSERT ON "NotificacionesVenta" FOR EACH ROW EXECUTE FUNCTION t6_reject();
            """);
        var next=Message();await Assert.ThrowsAsync<PostgresException>(()=>Process(db,next));
        Assert.Equal(0,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\" WHERE \"EventId\"=@id",new{id=next.EventId}));
        Assert.Equal(0,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\" WHERE \"EventId\"=@id",new{id=next.EventId}));
        await AssertReadUnchanged(db,prior.EventId);
        await c.ExecuteAsync("DROP TRIGGER t6_reject ON \"NotificacionesVenta\"");
        Assert.Equal(ProcessingOutcome.Processed,await Process(db,next));await AssertReadUnchanged(db,prior.EventId);
        Assert.Equal(2,await c.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\""));
    }
}
