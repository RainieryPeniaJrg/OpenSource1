/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;

namespace OpenSource1.Infrastructure.Integration;

/// <summary>Integration persistence has no foreign keys to immutable business books.</summary>
public static class IntegrationMapping
{
    public static void Configure(ModelBuilder model)
    {
        model.Entity<IntegrationOutbox>(e =>
        {
            e.ToTable("IntegrationOutbox", t =>
            {
                t.HasCheckConstraint("CK_Outbox_Version", "\"SchemaVersion\" > 0");
                t.HasCheckConstraint("CK_Outbox_Attempts", "\"Attempts\" >= 0");
                t.HasCheckConstraint("CK_Outbox_Payload", "octet_length(\"Payload\"::text) <= 65536");
                t.HasCheckConstraint("CK_Outbox_Lease", "(\"LeaseOwner\" IS NULL) = (\"LeaseUntilUtc\" IS NULL)");
            });
            e.HasKey(p => p.Id);
            e.Property(p => p.EventType).HasMaxLength(64);
            e.Property(p => p.FacturaId).HasMaxLength(20);
            e.Property(p => p.Payload).HasColumnType("jsonb");
            e.Property(p => p.LeaseOwner).HasMaxLength(128);
            e.Property(p => p.LastError).HasMaxLength(500);
            e.HasIndex(p => new { p.VentaId, p.EventType, p.SchemaVersion }).IsUnique();
            e.HasIndex(p => new { p.NextAttemptUtc, p.LeaseUntilUtc }).HasFilter("\"PublishedAtUtc\" IS NULL");
        });
        model.Entity<IntegrationInbox>(e =>
        {
            e.ToTable("IntegrationInbox");
            e.HasKey(p => new { p.ConsumerName, p.EventId });
            e.Property(p => p.ConsumerName).HasMaxLength(128);
            e.Property(p => p.PayloadHash).HasMaxLength(64);
        });
        model.Entity<VentaIdempotency>(e =>
        {
            e.ToTable("VentaIdempotency", t =>
            {
                t.HasCheckConstraint("CK_Idempotency_Result", "\"StatusCode\" IS NULL OR (\"StatusCode\" = 201 AND \"Body\" IS NOT NULL AND \"Location\" IS NOT NULL)");
                t.HasCheckConstraint("CK_Idempotency_Body", "octet_length(\"Body\") <= 65536");
            });
            e.HasKey(p => new { p.ActorId, p.Operation, p.Key });
            e.Property(p => p.ActorId).HasMaxLength(128);
            e.Property(p => p.Operation).HasMaxLength(32);
            e.Property(p => p.Key).HasMaxLength(128);
            e.Property(p => p.RequestHash).HasMaxLength(64);
            e.Property(p => p.Location).HasMaxLength(256);
        });
        model.Entity<NotificacionVenta>(e =>
        {
            e.ToTable("NotificacionesVenta");
            e.HasKey(p => p.EventId);
            e.Property(p => p.FacturaId).HasMaxLength(20);
            e.Property(p => p.Total).HasPrecision(18, 4);
            e.HasIndex(p => new { p.VentaId, p.CreatedAtUtc });
            e.HasIndex(p => new { p.CreatedAtUtc, p.EventId }).IsDescending();
        });
        model.Entity<NotificacionVentaLectura>(e =>
        {
            e.ToTable("NotificacionesVentaLecturas");
            e.HasKey(p => new { p.UserId, p.EventId });
            e.Property(p => p.UserId).HasColumnType("text").IsRequired();
            e.Property(p => p.LeidaAtUtc).HasColumnType("timestamp with time zone");
            e.HasOne<NotificacionVenta>().WithMany().HasForeignKey(p => p.EventId).OnDelete(DeleteBehavior.Restrict);
        });
    }
}

public sealed class IntegrationOutbox
{
    public Guid Id { get; set; }
    public Guid VentaId { get; set; }
    public required string FacturaId { get; set; }
    public required string EventType { get; set; }
    public int SchemaVersion { get; set; }
    public required string Payload { get; set; }
    public DateTimeOffset OccurredAtUtc { get; set; }
    public DateTimeOffset NextAttemptUtc { get; set; }
    public DateTimeOffset? PublishedAtUtc { get; set; }
    public int Attempts { get; set; }
    public string? LeaseOwner { get; set; }
    public DateTimeOffset? LeaseUntilUtc { get; set; }
    public string? LastError { get; set; }
}

public sealed class IntegrationInbox
{
    public required string ConsumerName { get; set; }
    public Guid EventId { get; set; }
    public required string PayloadHash { get; set; }
    public DateTimeOffset ProcessedAtUtc { get; set; }
}

public sealed class VentaIdempotency
{
    public required string ActorId { get; set; }
    public required string Operation { get; set; }
    public required string Key { get; set; }
    public required string RequestHash { get; set; }
    public DateTimeOffset CreatedAtUtc { get; set; }
    public int? StatusCode { get; set; }
    public string? Body { get; set; }
    public string? Location { get; set; }
    public Guid? VentaId { get; set; }
}

public sealed class NotificacionVenta
{
    public Guid EventId { get; set; }
    public Guid VentaId { get; set; }
    public required string FacturaId { get; set; }
    public Guid ClienteId { get; set; }
    public Guid ClienteFacturarAId { get; set; }
    public decimal Total { get; set; }
    public DateTimeOffset Fecha { get; set; }
    public DateTimeOffset CreatedAtUtc { get; set; }
}
