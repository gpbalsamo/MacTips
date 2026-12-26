FC = gfortran
FFLAGS = -O2 -Wall -fcheck=all
OBJ = hydraulics.o column.o budget.o
test: test_budget
	./test_budget
test_budget: $(OBJ) tests/test_budget.f90
	$(FC) $(FFLAGS) -o $@ $(OBJ) tests/test_budget.f90
%.o: src/%.f90
	$(FC) $(FFLAGS) -c $<
clean:
	rm -f *.o *.mod test_budget
