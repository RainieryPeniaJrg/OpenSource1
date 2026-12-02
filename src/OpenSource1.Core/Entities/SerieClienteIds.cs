/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities;

/// <summary>Serie <c>SOCIOS</c> (códigos de cliente), sembrada por SQL en la migración <c>ExtendSocioNegocio</c> con estos Ids.</summary>
public static class SerieClienteIds
{
    public const string Codigo = "SOCIOS";
    public static readonly Guid SerieId = Guid.Parse("d1000000-0000-0000-0000-000000000001");
    public static readonly Guid LineaSerieId = Guid.Parse("d1000000-0000-0000-0000-000000000002");
}
