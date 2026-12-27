FC = gfortran
FFLAGS = -O2 -Wall -fcheck=all -std=f2008
OBJ = constants.o heat_diffusion.o soil_props.o

test: test_heat
	./test_heat

test_heat: $(OBJ) tests/test_heat.f90
	$(FC) $(FFLAGS) -o $@ $(OBJ) tests/test_heat.f90

%.o: src/%.f90
	$(FC) $(FFLAGS) -c $<

clean:
	rm -f *.o *.mod test_heat
