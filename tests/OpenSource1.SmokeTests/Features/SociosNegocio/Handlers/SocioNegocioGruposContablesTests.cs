/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Moq;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.SociosNegocio.Commands;
using OpenSource1.Application.Features.SociosNegocio.Handlers;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Contabilidad;
using OpenSource1.Core.Enums;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Features.SociosNegocio.Handlers;

/// <summary>Clasificación contable del socio (Task 5.3): grupos opcionales en el alta y "null = conservar" en la modificación.</summary>
public sealed class SocioNegocioGruposContablesTests
{
    private sealed class Fake
    {
        public Fake()
        {
            UnitOfWork.Setup(u => u.Repository<SocioNegocio>()).Returns(Socios.Repo);
            UnitOfWork.Setup(u => u.Repository<TerminoPago>()).Returns(Terminos.Repo);
            UnitOfWork.Setup(u => u.Repository<GrupoNegocio>()).Returns(Negocio.Repo);
            UnitOfWork.Setup(u => u.Repository<GrupoIvaNegocio>()).Returns(IvaNegocio.Repo);
            UnitOfWork.Setup(u => u.Repository<GrupoClienteContable>()).Returns(ClienteContable.Repo);
            UnitOfWork.Setup(u => u.SaveChangesAsync(It.IsAny<CancellationToken>())).ReturnsAsync(1);
            UnitOfWork.Setup(u => u.BeginTransactionAsync(It.IsAny<CancellationToken>())).ReturnsAsync(new Mock<IAsyncDisposable>().Object);
            Generador.Setup(g => g.SiguientePorTipoAsync(TipoDocumentoSerie.Cliente, It.IsAny<DateOnly>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(Result<NumeroGenerado>.Exito(new NumeroGenerado("000001", null)));

            Nacional = Negocio.Agregar(new GrupoNegocio { Codigo = "NACIONAL", Descripcion = "Nacional" });
            Itbis = IvaNegocio.Agregar(new GrupoIvaNegocio { Codigo = "ITBIS18", Descripcion = "ITBIS" });
            General = ClienteContable.Agregar(new GrupoClienteContable { Codigo = "GENERAL", Descripcion = "General", CuentaCxCId = Guid.NewGuid() });
        }

        public Mock<IUnitOfWork> UnitOfWork { get; } = new();
        public Mock<IGeneradorNumeroDocumento> Generador { get; } = new();
        public RepositorioEnMemoria<SocioNegocio> Socios { get; } = new();
        public RepositorioEnMemoria<TerminoPago> Terminos { get; } = new();
        public RepositorioEnMemoria<GrupoNegocio> Negocio { get; } = new();
        public RepositorioEnMemoria<GrupoIvaNegocio> IvaNegocio { get; } = new();
        public RepositorioEnMemoria<GrupoClienteContable> ClienteContable { get; } = new();
        public GrupoNegocio Nacional { get; }
        public GrupoIvaNegocio Itbis { get; }
        public GrupoClienteContable General { get; }

        public CreateSocioNegocioCommandHandler Crear() => new(UnitOfWork.Object, Generador.Object);
        public UpdateSocioNegocioCommandHandler Modificar() => new(UnitOfWork.Object);

        public SocioNegocio Existente() => Socios.Agregar(new SocioNegocio
        {
            Codigo = "000009", NombreComercial = "Socio", GrupoNegocioId = Nacional.Id, GrupoIvaNegocioId = Itbis.Id, GrupoClienteContableId = General.Id
        });
    }

    private static CreateSocioNegocioCommand Alta(Guid? negocio, Guid? iva, Guid? cliente) => new(
        "Socio", null, TipoSocioNegocio.Cliente, TipoDocumentoFiscal.SinDocumento, null, null, null, null, null, null, null, null, null,
        0m, BloqueoSocioNegocio.Ninguno, null, negocio, iva, cliente);

    [Fact]
    public async Task Create_ConGrupos_LosAsignaYDevuelveSusCodigos()
    {
        var fake = new Fake();

        var result = await fake.Crear().Handle(Alta(fake.Nacional.Id, fake.Itbis.Id, fake.General.Id), default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        var guardado = Assert.Single(fake.Socios.Datos);
        Assert.Equal(fake.Nacional.Id, guardado.GrupoNegocioId);
        Assert.Equal(fake.Itbis.Id, guardado.GrupoIvaNegocioId);
        Assert.Equal(fake.General.Id, guardado.GrupoClienteContableId);
        Assert.Equal("NACIONAL", result.Valor.GrupoNegocioCodigo);
        Assert.Equal("ITBIS18", result.Valor.GrupoIvaNegocioCodigo);
        Assert.Equal("GENERAL", result.Valor.GrupoClienteContableCodigo);
    }

    private static (GrupoNegocio Negocio, GrupoIvaNegocio Iva, GrupoClienteContable Cliente) AgregarSemillas(Fake fake) => (
        fake.Negocio.Agregar(new GrupoNegocio { Codigo = "NACIONAL", Descripcion = "Nacional" }.ConId(GrupoContableIds.NegocioNacional)),
        fake.IvaNegocio.Agregar(new GrupoIvaNegocio { Codigo = "ITBIS18", Descripcion = "ITBIS" }.ConId(GrupoContableIds.IvaNegocioItbis18)),
        fake.ClienteContable.Agregar(new GrupoClienteContable { Codigo = "GENERAL", Descripcion = "General", CuentaCxCId = Guid.NewGuid() }
            .ConId(GrupoContableIds.ClienteContableGeneral)));

    [Fact]
    public async Task Create_SinGrupos_TomaLasSemillasPorDefecto()
    {
        var fake = new Fake();
        AgregarSemillas(fake);

        var result = await fake.Crear().Handle(Alta(null, null, null), default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        var guardado = Assert.Single(fake.Socios.Datos);
        Assert.Equal(GrupoContableIds.NegocioNacional, guardado.GrupoNegocioId);
        Assert.Equal(GrupoContableIds.IvaNegocioItbis18, guardado.GrupoIvaNegocioId);
        Assert.Equal(GrupoContableIds.ClienteContableGeneral, guardado.GrupoClienteContableId);
        Assert.Equal("NACIONAL", result.Valor.GrupoNegocioCodigo);
        Assert.Equal("GENERAL", result.Valor.GrupoClienteContableCodigo);
    }

    [Fact]
    public async Task Create_SinGrupos_ConUnaSemillaBorrada_LaDejaNull_YNoFalla()
    {
        var fake = new Fake();
        var semillas = AgregarSemillas(fake);
        semillas.Cliente.IsDeleted = true;

        var result = await fake.Crear().Handle(Alta(null, null, null), default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        var guardado = Assert.Single(fake.Socios.Datos);
        Assert.Equal(GrupoContableIds.NegocioNacional, guardado.GrupoNegocioId);
        Assert.Null(guardado.GrupoClienteContableId);
    }

    [Fact]
    public async Task Update_SinGrupos_NoAplicaSemillas_ConservaElNull()
    {
        var fake = new Fake();
        AgregarSemillas(fake);
        var socio = fake.Socios.Agregar(new SocioNegocio { Codigo = "000010", NombreComercial = "Sin grupos" });

        var result = await fake.Modificar().Handle(SocioNegocioTestData.Update(socio.Id, nombreComercial: "Renombrado"), default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        Assert.Null(socio.GrupoNegocioId);
        Assert.Null(socio.GrupoIvaNegocioId);
        Assert.Null(socio.GrupoClienteContableId);
    }

    [Theory]
    [InlineData("GrupoNegocioId")]
    [InlineData("GrupoIvaNegocioId")]
    [InlineData("GrupoClienteContableId")]
    public async Task Create_GrupoInexistente_Devuelve400GrupoInvalido_YNoGuarda(string campo)
    {
        var fake = new Fake();
        var inexistente = Guid.NewGuid();

        var result = await fake.Crear().Handle(Alta(
            campo == "GrupoNegocioId" ? inexistente : fake.Nacional.Id,
            campo == "GrupoIvaNegocioId" ? inexistente : fake.Itbis.Id,
            campo == "GrupoClienteContableId" ? inexistente : fake.General.Id), default);

        Assert.True(result.EsFallo);
        Assert.Equal("socio_negocio.grupo_invalido", result.Errores[0].Codigo);
        Assert.Equal(campo, result.Errores[0].Campo);
        Assert.Empty(fake.Socios.Datos);
        fake.UnitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Update_SinGrupos_ConservaLosGuardados()
    {
        var fake = new Fake();
        var socio = fake.Existente();

        var result = await fake.Modificar().Handle(SocioNegocioTestData.Update(socio.Id, nombreComercial: "Renombrado"), default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        Assert.Equal(fake.Nacional.Id, socio.GrupoNegocioId);
        Assert.Equal(fake.Itbis.Id, socio.GrupoIvaNegocioId);
        Assert.Equal(fake.General.Id, socio.GrupoClienteContableId);
        Assert.Equal("GENERAL", result.Valor.GrupoClienteContableCodigo);
    }

    [Fact]
    public async Task Update_CambiaElGrupoDeNegocio_ConservaLosDemas()
    {
        var fake = new Fake();
        var socio = fake.Existente();
        var exterior = fake.Negocio.Agregar(new GrupoNegocio { Codigo = "EXTERIOR", Descripcion = "Exterior" });

        var result = await fake.Modificar().Handle(
            SocioNegocioTestData.Update(socio.Id) with { GrupoNegocioId = exterior.Id }, default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Mensaje : null);
        Assert.Equal(exterior.Id, socio.GrupoNegocioId);
        Assert.Equal(fake.General.Id, socio.GrupoClienteContableId);
        Assert.Equal("EXTERIOR", result.Valor.GrupoNegocioCodigo);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Update_GrupoInexistenteOGuidVacio_Devuelve400YNoModifica(bool guidVacio)
    {
        var fake = new Fake();
        var socio = fake.Existente();

        var result = await fake.Modificar().Handle(
            SocioNegocioTestData.Update(socio.Id, nombreComercial: "Otro") with { GrupoClienteContableId = guidVacio ? Guid.Empty : Guid.NewGuid() },
            default);

        Assert.True(result.EsFallo);
        Assert.Equal("socio_negocio.grupo_invalido", result.Errores[0].Codigo);
        Assert.Equal("GrupoClienteContableId", result.Errores[0].Campo);
        Assert.Equal(fake.General.Id, socio.GrupoClienteContableId);
        Assert.Equal("Socio", socio.NombreComercial);
        fake.UnitOfWork.Verify(u => u.SaveChangesAsync(It.IsAny<CancellationToken>()), Times.Never);
    }
}
