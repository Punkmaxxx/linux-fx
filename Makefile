# FxSound for Linux - build (AGPL-3.0-or-later)
CC ?= gcc
CXX ?= g++
VENDOR := vendor/fxsound-dsp
INCLUDES := -Icompat/include -Iengine $(addprefix -I,$(shell find $(VENDOR) -type d))
CFLAGS := -O2 -fPIC -D_GNU_SOURCE -DPT_NON_MFC -DDSPSOFT_TARGET -DPT_DSP_BUILD=PT_DSP_DFX -w $(INCLUDES)
CXXFLAGS := $(CFLAGS)
PRE_C := -include compat/preinclude_c.h
PRE_CPP := -include compat/preinclude_cpp.h

VENDOR_C_SRCS := ptComSftDfx/Comsftwr.c ptechDsp/Aural/Aural032/Auralp32.c ptechDsp/Aural/Aural0/Auralp.c ptechDsp/Dly32/Dly832/dly8p32.c ptechDsp/Dly8/Dly8p.c ptechDsp/Lex/Lex16/Lex16.c ptechDsp/Lex/Lex32/Lex32.c ptechDsp/Maximizer/Maxi16/Maxi16.c ptechDsp/Maximizer/Maxi32/Maxi32.c ptechDsp/Peq/Peq832/peq8p32.c ptechDsp/Peq/Peq8/peq8p.c ptechDsp/Play/Play16/Play16.c ptechDsp/Play/Play32/Play32.c ptechDsp/wide/Wide16/Wide16.c ptechDsp/wide/Wide32/Wide32.c
VENDOR_CPP_SRCS := ptComSftDfx/ComsftwrCPP.cpp ptutil/COM/Com.cpp ptutil/COM/Comeprom.cpp ptutil/COM/Comget.cpp ptutil/COM/ComMem.cpp ptutil/COM/Compass.cpp ptutil/COM/Comread.cpp ptutil/COM/Comwave.cpp ptutil/COM/Comwrite.cpp ptutil/dfxp/dfxpComm.cpp ptutil/dfxp/dfxpEq.cpp ptutil/dfxp/dfxpGet.cpp ptutil/dfxp/dfxpInit.cpp ptutil/dfxp/dfxpProcess.cpp ptutil/dfxp/dfxpProcessClear.cpp ptutil/dfxp/dfxpProcessInt.cpp ptutil/dfxp/dfxpProcessReal.cpp ptutil/dfxp/dfxpQnt.cpp ptutil/dfxp/dfxpQuit.cpp ptutil/dfxp/dfxpRegistryStandard.cpp ptutil/dfxp/dfxpSession.cpp ptutil/dfxp/dfxpSet.cpp ptutil/dfxp/dfxpSpectrum.cpp ptutil/dfxp/dfxpUniversal.cpp ptutil/dfxSharedUtil/dfxSharedUtil.cpp ptutil/DspUtil/BinauralSync/BinauralSynGet.cpp ptutil/DspUtil/BinauralSync/BinauralSynInit.cpp ptutil/DspUtil/BinauralSync/BinauralSynProcess.cpp ptutil/DspUtil/BinauralSync/BinauralSynSet.cpp ptutil/DspUtil/GraphicEq/GraphicEqGet.cpp ptutil/DspUtil/GraphicEq/GraphicEqInit.cpp ptutil/DspUtil/GraphicEq/GraphicEqInitBands.cpp ptutil/DspUtil/GraphicEq/GraphicEqInitSections.cpp ptutil/DspUtil/GraphicEq/GraphicEqProcess.cpp ptutil/DspUtil/GraphicEq/GraphicEqSet.cpp ptutil/DspUtil/spectrum/spectrumGet.cpp ptutil/DspUtil/spectrum/spectrumInit.cpp ptutil/DspUtil/spectrum/spectrumMessageValues.cpp ptutil/DspUtil/spectrum/spectrumProcess.cpp ptutil/DspUtil/spectrum/spectrumReset.cpp ptutil/DspUtil/spectrum/spectrumSet.cpp ptutil/DspUtil/SurroundSyn/SurroundSynInit.cpp ptutil/DspUtil/SurroundSyn/SurroundSynProcess.cpp ptutil/Filt/Fil12But.cpp ptutil/Filt/FiltCalcBiqd.cpp ptutil/Filt/FiltCalcFilterResponse.cpp ptutil/Filt/FiltRun.cpp ptutil/Filt/FiltbiqdSos.cpp ptutil/Filt/Filtpoly.cpp ptutil/Qnt/Qnt.cpp ptutil/Qnt/Qnt2But.cpp ptutil/Qnt/QntitoBoostCut.cpp ptutil/Qnt/Qntitol.cpp ptutil/Qnt/Qntitor.cpp ptutil/Qnt/Qntitor2.cpp ptutil/Qnt/Qntrtoi.cpp ptutil/Qnt/Qntrtol.cpp ptutil/Qnt/Qntrtor.cpp ptutil/realSample/realSampleForceLegalValues.cpp ptutil/SOS/Sos.cpp ptutil/SOS/SosGet.cpp ptutil/SOS/SosProcess.cpp ptutil/SOS/SosSet.cpp ptutil/PWAV/PwavConvert.cpp ptutil/MTH/MthBuffer.cpp ptutil/MTH/MthLinearRegression.cpp ptutil/MTH/MthRand.cpp ptutil/MTH/MthRegion.cpp ptutil/MTH/MthStat.cpp ptutil/MTH/MthTrig.cpp ptutil/MTH/MthUtil.cpp ptutil/MTH/MthWarp.cpp ptutil/MTH/Mthcrypt.cpp ptutil/MTH/Mthfreq.cpp ptutil/pstr/pstr.cpp ptutil/pstr/pstrArray.cpp ptutil/pstr/pstrArraySort.cpp ptutil/pstr/pstrCompare.cpp ptutil/pstr/pstrExtension.cpp ptutil/pstr/pstrHidden.cpp ptutil/pstr/pstrTimeDisplay.cpp ptutil/pstr/pstrURL.cpp ptutil/pstr/pstrUserLibraryFilename.cpp ptutil/pstr/pstrWide.cpp ptutil/pstr/pstrXML.cpp
VENDOR_OBJS := build/obj/Comsftwr.o build/obj/ComsftwrCPP.o build/obj/Auralp32.o build/obj/Auralp.o build/obj/dly8p32.o build/obj/Dly8p.o build/obj/Lex16.o build/obj/Lex32.o build/obj/Maxi16.o build/obj/Maxi32.o build/obj/peq8p32.o build/obj/peq8p.o build/obj/Play16.o build/obj/Play32.o build/obj/Wide16.o build/obj/Wide32.o build/obj/Com.o build/obj/Comeprom.o build/obj/Comget.o build/obj/ComMem.o build/obj/Compass.o build/obj/Comread.o build/obj/Comwave.o build/obj/Comwrite.o build/obj/dfxpComm.o build/obj/dfxpEq.o build/obj/dfxpGet.o build/obj/dfxpInit.o build/obj/dfxpProcess.o build/obj/dfxpProcessClear.o build/obj/dfxpProcessInt.o build/obj/dfxpProcessReal.o build/obj/dfxpQnt.o build/obj/dfxpQuit.o build/obj/dfxpRegistryStandard.o build/obj/dfxpSession.o build/obj/dfxpSet.o build/obj/dfxpSpectrum.o build/obj/dfxpUniversal.o build/obj/dfxSharedUtil.o build/obj/BinauralSynGet.o build/obj/BinauralSynInit.o build/obj/BinauralSynProcess.o build/obj/BinauralSynSet.o build/obj/GraphicEqGet.o build/obj/GraphicEqInit.o build/obj/GraphicEqInitBands.o build/obj/GraphicEqInitSections.o build/obj/GraphicEqProcess.o build/obj/GraphicEqSet.o build/obj/spectrumGet.o build/obj/spectrumInit.o build/obj/spectrumMessageValues.o build/obj/spectrumProcess.o build/obj/spectrumReset.o build/obj/spectrumSet.o build/obj/SurroundSynInit.o build/obj/SurroundSynProcess.o build/obj/Fil12But.o build/obj/FiltCalcBiqd.o build/obj/FiltCalcFilterResponse.o build/obj/FiltRun.o build/obj/FiltbiqdSos.o build/obj/Filtpoly.o build/obj/Qnt.o build/obj/Qnt2But.o build/obj/QntitoBoostCut.o build/obj/Qntitol.o build/obj/Qntitor.o build/obj/Qntitor2.o build/obj/Qntrtoi.o build/obj/Qntrtol.o build/obj/Qntrtor.o build/obj/realSampleForceLegalValues.o build/obj/Sos.o build/obj/SosGet.o build/obj/SosProcess.o build/obj/SosSet.o build/obj/PwavConvert.o build/obj/MthBuffer.o build/obj/MthLinearRegression.o build/obj/MthRand.o build/obj/MthRegion.o build/obj/MthStat.o build/obj/MthTrig.o build/obj/MthUtil.o build/obj/MthWarp.o build/obj/Mthcrypt.o build/obj/Mthfreq.o build/obj/pstr.o build/obj/pstrArray.o build/obj/pstrArraySort.o build/obj/pstrCompare.o build/obj/pstrExtension.o build/obj/pstrHidden.o build/obj/pstrTimeDisplay.o build/obj/pstrURL.o build/obj/pstrUserLibraryFilename.o build/obj/pstrWide.o build/obj/pstrXML.o
COMPAT_OBJS := build/obj/compat.o build/obj/compat_cpp.o

.PHONY: all clean tests deb
all: build/libfxsound_ladspa.so
build/obj:
	mkdir -p build/obj

build/obj/Comsftwr.o: $(VENDOR)/ptComSftDfx/Comsftwr.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Auralp32.o: $(VENDOR)/ptechDsp/Aural/Aural032/Auralp32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Auralp.o: $(VENDOR)/ptechDsp/Aural/Aural0/Auralp.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/dly8p32.o: $(VENDOR)/ptechDsp/Dly32/Dly832/dly8p32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Dly8p.o: $(VENDOR)/ptechDsp/Dly8/Dly8p.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Lex16.o: $(VENDOR)/ptechDsp/Lex/Lex16/Lex16.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Lex32.o: $(VENDOR)/ptechDsp/Lex/Lex32/Lex32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Maxi16.o: $(VENDOR)/ptechDsp/Maximizer/Maxi16/Maxi16.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Maxi32.o: $(VENDOR)/ptechDsp/Maximizer/Maxi32/Maxi32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/peq8p32.o: $(VENDOR)/ptechDsp/Peq/Peq832/peq8p32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/peq8p.o: $(VENDOR)/ptechDsp/Peq/Peq8/peq8p.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Play16.o: $(VENDOR)/ptechDsp/Play/Play16/Play16.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Play32.o: $(VENDOR)/ptechDsp/Play/Play32/Play32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Wide16.o: $(VENDOR)/ptechDsp/wide/Wide16/Wide16.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/Wide32.o: $(VENDOR)/ptechDsp/wide/Wide32/Wide32.c | build/obj
	$(CC) $(CFLAGS) $(PRE_C) -c $< -o $@
build/obj/ComsftwrCPP.o: $(VENDOR)/ptComSftDfx/ComsftwrCPP.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Com.o: $(VENDOR)/ptutil/COM/Com.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Comeprom.o: $(VENDOR)/ptutil/COM/Comeprom.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Comget.o: $(VENDOR)/ptutil/COM/Comget.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/ComMem.o: $(VENDOR)/ptutil/COM/ComMem.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Compass.o: $(VENDOR)/ptutil/COM/Compass.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Comread.o: $(VENDOR)/ptutil/COM/Comread.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Comwave.o: $(VENDOR)/ptutil/COM/Comwave.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Comwrite.o: $(VENDOR)/ptutil/COM/Comwrite.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpComm.o: $(VENDOR)/ptutil/dfxp/dfxpComm.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpEq.o: $(VENDOR)/ptutil/dfxp/dfxpEq.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpGet.o: $(VENDOR)/ptutil/dfxp/dfxpGet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpInit.o: $(VENDOR)/ptutil/dfxp/dfxpInit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpProcess.o: $(VENDOR)/ptutil/dfxp/dfxpProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpProcessClear.o: $(VENDOR)/ptutil/dfxp/dfxpProcessClear.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpProcessInt.o: $(VENDOR)/ptutil/dfxp/dfxpProcessInt.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpProcessReal.o: $(VENDOR)/ptutil/dfxp/dfxpProcessReal.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpQnt.o: $(VENDOR)/ptutil/dfxp/dfxpQnt.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpQuit.o: $(VENDOR)/ptutil/dfxp/dfxpQuit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpRegistryStandard.o: $(VENDOR)/ptutil/dfxp/dfxpRegistryStandard.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpSession.o: $(VENDOR)/ptutil/dfxp/dfxpSession.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpSet.o: $(VENDOR)/ptutil/dfxp/dfxpSet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpSpectrum.o: $(VENDOR)/ptutil/dfxp/dfxpSpectrum.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxpUniversal.o: $(VENDOR)/ptutil/dfxp/dfxpUniversal.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/dfxSharedUtil.o: $(VENDOR)/ptutil/dfxSharedUtil/dfxSharedUtil.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/BinauralSynGet.o: $(VENDOR)/ptutil/DspUtil/BinauralSync/BinauralSynGet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/BinauralSynInit.o: $(VENDOR)/ptutil/DspUtil/BinauralSync/BinauralSynInit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/BinauralSynProcess.o: $(VENDOR)/ptutil/DspUtil/BinauralSync/BinauralSynProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/BinauralSynSet.o: $(VENDOR)/ptutil/DspUtil/BinauralSync/BinauralSynSet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqGet.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqGet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqInit.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqInit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqInitBands.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqInitBands.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqInitSections.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqInitSections.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqProcess.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/GraphicEqSet.o: $(VENDOR)/ptutil/DspUtil/GraphicEq/GraphicEqSet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumGet.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumGet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumInit.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumInit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumMessageValues.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumMessageValues.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumProcess.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumReset.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumReset.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/spectrumSet.o: $(VENDOR)/ptutil/DspUtil/spectrum/spectrumSet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/SurroundSynInit.o: $(VENDOR)/ptutil/DspUtil/SurroundSyn/SurroundSynInit.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/SurroundSynProcess.o: $(VENDOR)/ptutil/DspUtil/SurroundSyn/SurroundSynProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Fil12But.o: $(VENDOR)/ptutil/Filt/Fil12But.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/FiltCalcBiqd.o: $(VENDOR)/ptutil/Filt/FiltCalcBiqd.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/FiltCalcFilterResponse.o: $(VENDOR)/ptutil/Filt/FiltCalcFilterResponse.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/FiltRun.o: $(VENDOR)/ptutil/Filt/FiltRun.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/FiltbiqdSos.o: $(VENDOR)/ptutil/Filt/FiltbiqdSos.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Filtpoly.o: $(VENDOR)/ptutil/Filt/Filtpoly.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qnt.o: $(VENDOR)/ptutil/Qnt/Qnt.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qnt2But.o: $(VENDOR)/ptutil/Qnt/Qnt2But.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/QntitoBoostCut.o: $(VENDOR)/ptutil/Qnt/QntitoBoostCut.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntitol.o: $(VENDOR)/ptutil/Qnt/Qntitol.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntitor.o: $(VENDOR)/ptutil/Qnt/Qntitor.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntitor2.o: $(VENDOR)/ptutil/Qnt/Qntitor2.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntrtoi.o: $(VENDOR)/ptutil/Qnt/Qntrtoi.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntrtol.o: $(VENDOR)/ptutil/Qnt/Qntrtol.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Qntrtor.o: $(VENDOR)/ptutil/Qnt/Qntrtor.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/realSampleForceLegalValues.o: $(VENDOR)/ptutil/realSample/realSampleForceLegalValues.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Sos.o: $(VENDOR)/ptutil/SOS/Sos.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/SosGet.o: $(VENDOR)/ptutil/SOS/SosGet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/SosProcess.o: $(VENDOR)/ptutil/SOS/SosProcess.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/SosSet.o: $(VENDOR)/ptutil/SOS/SosSet.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/PwavConvert.o: $(VENDOR)/ptutil/PWAV/PwavConvert.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthBuffer.o: $(VENDOR)/ptutil/MTH/MthBuffer.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthLinearRegression.o: $(VENDOR)/ptutil/MTH/MthLinearRegression.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthRand.o: $(VENDOR)/ptutil/MTH/MthRand.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthRegion.o: $(VENDOR)/ptutil/MTH/MthRegion.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthStat.o: $(VENDOR)/ptutil/MTH/MthStat.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthTrig.o: $(VENDOR)/ptutil/MTH/MthTrig.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthUtil.o: $(VENDOR)/ptutil/MTH/MthUtil.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/MthWarp.o: $(VENDOR)/ptutil/MTH/MthWarp.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Mthcrypt.o: $(VENDOR)/ptutil/MTH/Mthcrypt.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/Mthfreq.o: $(VENDOR)/ptutil/MTH/Mthfreq.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstr.o: $(VENDOR)/ptutil/pstr/pstr.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrArray.o: $(VENDOR)/ptutil/pstr/pstrArray.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrArraySort.o: $(VENDOR)/ptutil/pstr/pstrArraySort.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrCompare.o: $(VENDOR)/ptutil/pstr/pstrCompare.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrExtension.o: $(VENDOR)/ptutil/pstr/pstrExtension.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrHidden.o: $(VENDOR)/ptutil/pstr/pstrHidden.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrTimeDisplay.o: $(VENDOR)/ptutil/pstr/pstrTimeDisplay.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrURL.o: $(VENDOR)/ptutil/pstr/pstrURL.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrUserLibraryFilename.o: $(VENDOR)/ptutil/pstr/pstrUserLibraryFilename.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrWide.o: $(VENDOR)/ptutil/pstr/pstrWide.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/pstrXML.o: $(VENDOR)/ptutil/pstr/pstrXML.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@

build/obj/compat.o: compat/src/compat.c | build/obj
	$(CC) $(CFLAGS) -c $< -o $@
build/obj/compat_cpp.o: compat/src/compat_cpp.cpp | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/fx_dsp.o: engine/fx_dsp.cpp engine/fx_dsp.h | build/obj
	$(CXX) $(CXXFLAGS) $(PRE_CPP) -c $< -o $@
build/obj/fx_ladspa.o: engine/fx_ladspa.cpp engine/fx_dsp.h engine/fx_shm.h | build/obj
	$(CXX) -O2 -fPIC -fvisibility=hidden -w -Iengine -c $< -o $@

LADSPA_MAP := build/fx_ladspa.map
$(LADSPA_MAP): | build/obj
	printf '{ global: ladspa_descriptor; local: *; };\n' > $@

build/libfxsound_ladspa.so: $(VENDOR_OBJS) $(COMPAT_OBJS) build/obj/fx_dsp.o build/obj/fx_ladspa.o $(LADSPA_MAP)
	$(CXX) -shared -o $@ $(VENDOR_OBJS) $(COMPAT_OBJS) build/obj/fx_dsp.o build/obj/fx_ladspa.o -lm -Wl,--version-script=$(LADSPA_MAP)

TEST_ENGINE_OBJS := $(VENDOR_OBJS) $(COMPAT_OBJS) build/obj/fx_dsp.o
build/engine_test: tests/engine_test.cpp $(TEST_ENGINE_OBJS) | build/obj
	$(CXX) -O2 -Iengine -c tests/engine_test.cpp -o build/obj/engine_test.o
	$(CXX) -o $@ build/obj/engine_test.o $(TEST_ENGINE_OBJS) -lm
build/ladspa_probe: tests/ladspa_probe.cpp | build/obj
	$(CXX) -O2 -Iengine -o $@ tests/ladspa_probe.cpp -ldl -lm

tests: build/engine_test build/ladspa_probe build/libfxsound_ladspa.so

clean:
	rm -rf build/obj build/libfxsound_ladspa.so build/engine_test build/ladspa_probe

deb:
	bash packaging/build_deb.sh

test-pipeline:
	/usr/bin/python3 tests/test_pipeline.py

test-gui:
	QT_QPA_PLATFORM=offscreen /usr/bin/python3 tests/test_gui.py
