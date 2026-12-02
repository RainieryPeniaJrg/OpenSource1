/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Infrastructure.Bootstrap;

public enum SeedProfile { Base, Demo, Test }
public sealed record SeedStage(string Name, int Created, int Existing);
public sealed record SeedReport(bool Success, IReadOnlyList<SeedStage> Stages, string? Cause = null);

/// <summary>Versioned identities for synthetic demo data. Never reseed an existing business ledger.</summary>
public static class SeedManifest
{
    public const int Version = 1;
    public static readonly Guid Client = Guid.Parse("aa310000-0000-0000-0000-000000000001");
    public static readonly Guid Product = Guid.Parse("aa310000-0000-0000-0000-000000000002");
    public static readonly Guid Batch = Guid.Parse("aa310000-0000-0000-0000-000000000003");
    public static readonly Guid Line = Guid.Parse("aa310000-0000-0000-0000-000000000004");
    public static readonly Guid Terms = Guid.Parse("aa310000-0000-0000-0000-000000000005");
}
